"""Walk a character from level 1 to 60 through the guide's own logic and report how the route goes.

    uv run --directory mcp python ../tools/route_sim.py            # writes docs/QA/route-simulation.md
    uv run --directory mcp python ../tools/route_sim.py --print    # also prints each run's zone list

One run per starting race and one class quest check per class. The walk uses the same Lua the
addon uses (RidersOfBrohan_Data/API.lua through db.py):

* zone choice: stay while the current zone still has a quest for you (completionist), else go to
  the top of `DB.ZoneOverview` from where you are (staying beats moving, the sea counts against);
* a quest belongs to the zone where its work is (`DB.Area`), not where its giver stands;
* quests: `DB.Available` (level-1 .. level+2, prerequisites done), lowest level first, skipping
  group and dungeon quests;
* each quest's objective spot is `DB.BestSpot` at the level you are when you take it.

XP is quest XP (Classic level-difference reduction) plus the kills its objectives need (Classic mob
XP, drop chance counted). That leaves out mobs killed on the way, so real players run ahead of these
levels, and the report says where the route would make you grind. It's a model, not the game: use
it to find gaps, loops and bad camps, then check those in game.

What it flags:
  gaps          levels where no zone has 3+ quests for you (the guide sends you to dungeons/grinding)
  thin levels   only zones with one or two solo quests are left: a good time for a dungeon
  hard camps    the best spot for a quest is still hard (+2/+3) or deadly (+4) when you take it
  loops         a quest whose next part is worked at the same place (ReturnsHere): the guide should
                tell you before you walk back to town
  left behind   at-level quests still open in a zone when the walk moves on
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp"))
from wowguide_mcp import db  # noqa: E402

# Classic XP to the next level (Forever keeps the Classic curve: 4,084,700 to 60).
XP_TO_NEXT = [0, 400, 900, 1400, 2100, 2800, 3600, 4500, 5400, 6500, 7600, 8800, 10100, 11400, 12900, 14400,
              16000, 17700, 19400, 21300, 23200, 25200, 27300, 29400, 31700, 34000, 36400, 38900, 41400, 44300,
              47400, 50800, 54500, 58600, 62800, 67100, 71600, 76100, 80800, 85700, 90700, 95800, 101000, 106300,
              111800, 117500, 123200, 129100, 135100, 141200, 147500, 153900, 160400, 167100, 173900, 180800,
              187900, 195000, 202300, 209800]
assert sum(XP_TO_NEXT) == 4084700

STARTS = [  # race, faction, class used for the walk, start map
    ("Human", "A", "WARRIOR", 1429), ("Dwarf", "A", "PALADIN", 1426), ("Gnome", "A", "MAGE", 1426),
    ("Night Elf", "A", "DRUID", 1438),
    ("Orc", "H", "WARRIOR", 1411), ("Troll", "H", "SHAMAN", 1411), ("Tauren", "H", "DRUID", 1412),
    ("Undead", "H", "PRIEST", 1420),
]
CLASSES = {"A": ["WARRIOR", "PALADIN", "HUNTER", "ROGUE", "PRIEST", "MAGE", "WARLOCK", "DRUID"],
           "H": ["WARRIOR", "SHAMAN", "HUNTER", "ROGUE", "PRIEST", "MAGE", "WARLOCK", "DRUID"]}
CLASS_RACE = {"A": {"WARRIOR": "Human", "PALADIN": "Human", "HUNTER": "Dwarf", "ROGUE": "Human", "PRIEST": "Human",
                    "MAGE": "Human", "WARLOCK": "Human", "DRUID": "Night Elf"},
              "H": {"WARRIOR": "Orc", "SHAMAN": "Orc", "HUNTER": "Orc", "ROGUE": "Orc", "PRIEST": "Undead",
                    "MAGE": "Undead", "WARLOCK": "Orc", "DRUID": "Tauren"}}


def quest_xp(base: int, qlevel: int | None, level: int) -> int:
    """Classic: full XP up to 5 levels over the quest, then 80/60/40/20%, then 10%."""
    if not qlevel:
        return base
    d = level - qlevel
    if d <= 5:
        return base
    return int(base * {6: 0.8, 7: 0.6, 8: 0.4, 9: 0.2}.get(d, 0.1))


def mob_xp(mob: int, level: int) -> int:
    """Classic solo kill XP for a non-elite mob."""
    if mob <= db._ns()[1].DB.GrayLevel(level):
        return 0
    base = level * 5 + 45
    if mob >= level:
        return int(base * (1 + 0.05 * min(mob - level, 4)))
    zd = 5 if level <= 7 else 6 if level <= 9 else 7 if level <= 11 else 8 if level <= 15 else 9 if level <= 19 \
        else 10 if level <= 29 else 11 if level <= 39 else 12 if level <= 44 else 13 if level <= 49 else 14 if level <= 54 else 15
    return int(base * (1 - (level - mob) / zd))


def kill_xp(lua, DB, q, who, level: int) -> int:
    """XP from the kills a quest's objectives need, at the spot the guide would pick."""
    total = 0
    best = DB.BestSpot(q, who)
    best = best[0] if isinstance(best, tuple) else best
    mob = int(best.lo) if best is not None and best.lo else (int(q.l) if q.l else level)
    for k in (q.k.values() if q.k else []):
        total += int(k[2] or 1) * mob_xp(mob, level)
    for it in (q.it.values() if q.it else []):
        chance = float(best.chance) if best is not None and best.chance and best.kind == "drop" else 0
        if chance:
            total += int(int(it[2] or 1) / max(chance, 0.1)) * mob_xp(mob, level)
    return total


def walk(race: str, faction: str, cls: str, start: int, lua, ns, log: bool = False) -> dict:
    DB = ns.DB
    level, xp, done = 1, 0, {}
    done_t = lua.table()
    zone = start
    path: list[list] = []  # [map, level in, level out, quests]
    gaps, hard, loops, left = [], [], [], []
    thin: set[int] = set()  # levels where only 1-2 quest zones were left
    xp_q = xp_k = 0
    quests_done = 0
    steps = 0
    crossings = 0

    def who():
        return lua.table_from({"faction": faction, "race": race, "class": cls, "level": level})

    def gain(n: int):
        nonlocal xp, level
        xp += n
        while level < 60 and xp >= XP_TO_NEXT[level]:
            xp -= XP_TO_NEXT[level]
            level += 1

    def work_map(q, w):
        a = (q.k or q.it) and DB.Area(q, w)
        return int((a and a.map) or (q.el and q.el[1]) or (q.sl and q.sl[1]) or 0)

    def here(w, above=2):
        out = []
        for i in DB.Available(w, done_t, None, lua.table_from({"above": above})).values():
            q = ns.quests[i]
            if DB.QuestKind(q) in ("dungeon", "group"):
                continue
            if work_map(q, w) != zone:
                continue
            if q.l and q.l < DB.GrayLevel(level):
                continue
            out.append(int(i))
        return out

    path.append([zone, level, level, 0])
    while level < 60 and steps < 4000:
        steps += 1
        w = who()
        ids = here(w)
        if len(ids) < 1:
            zones = list(DB.ZoneOverview(w, done_t, None, zone).values())
            # the zone we just finished can come back on top with one or two leftovers; skip it
            zones = [z for z in zones if int(z.map) != zone or z.quests >= 3 or z.thin]
            if not zones:
                # nothing to quest at this level: count it and grind one level
                if not gaps or gaps[-1][1] != level:
                    gaps.append((faction, level, ns.zones[zone] if ns.zones else zone))
                gain(XP_TO_NEXT[level] - xp)
                continue
            nxt = int(zones[0].map)
            if nxt != zone:
                if DB.CONTINENT[nxt] and DB.CONTINENT[zone] and DB.CONTINENT[nxt] != DB.CONTINENT[zone]:
                    crossings += 1
                path[-1][2] = level
                zone = nxt
                path.append([zone, level, level, 0])
            ids = here(w, 3 if zones[0].thin else 2)
            if zones[0].thin:
                thin.add(level)
            if not ids:
                gain(XP_TO_NEXT[level] - xp)
                continue
        qid = ids[0]
        q = ns.quests[qid]
        best = DB.BestSpot(q, w)
        best = best[0] if isinstance(best, tuple) else best
        if best is not None and best.fit in ("hard", "deadly") and best.kind != "object":
            hard.append((level, qid, q.n, best.name, int(best.lo or 0), int(best.hi or 0), best.fit, bool(best.est)))
        rh = list(DB.ReturnsHere(qid, w).values())
        if rh:
            loops.append((level, qid, q.n, int(rh[0]), ns.quests[rh[0]].n))
        a = quest_xp(int(q.xp or 0), int(q.l) if q.l else None, level)
        b = kill_xp(lua, DB, q, w, level)
        xp_q += a
        xp_k += b
        done[qid] = True
        done_t[qid] = True
        quests_done += 1
        path[-1][3] += 1
        before = zone
        gain(a + b)
        # when the walk moves on, note what this zone still had at the old level
        if before == zone and not here(who()):
            pass
    path[-1][2] = level
    # left behind: quests in zones we visited that a character at that zone's exit level could still do
    for z, _lin, lout, _n in path:
        w = lua.table_from({"faction": faction, "race": race, "class": cls, "level": lout})
        cnt = 0
        for i in DB.Available(w, done_t, None, lua.table_from({"above": 0})).values():
            q = ns.quests[i]
            if q.sl and q.sl[1] == z and DB.QuestKind(q) not in ("dungeon", "group") and q.l and q.l >= lout - 2:
                cnt += 1
        if cnt:
            left.append((ns.zones[z] if ns.zones else z, lout, cnt))
    if log:
        print(race, faction, cls, [(ns.zones[p[0]] if ns.zones else p[0], p[1], p[2], p[3]) for p in path])
    return {"race": race, "faction": faction, "cls": cls, "path": path, "gaps": gaps, "hard": hard, "loops": loops, "left": left, "thin": sorted(thin),
                "level": level, "quests": quests_done, "xp_q": xp_q, "xp_k": xp_k, "steps": steps, "crossings": crossings}


def class_quests(lua, ns) -> dict:
    """Class quests per class and 10-level band, and how many have a giver on the map."""
    DB = ns.DB
    out = {}
    for f, classes in CLASSES.items():
        for c in classes:
            w = lua.table_from({"faction": f, "class": c, "race": CLASS_RACE[f][c]})
            bands = [0] * 6
            placed = 0
            names = []
            for i in ns.quests:
                q = ns.quests[i]
                if not q.c or not q.l:
                    continue
                ok = DB.Eligible(q, w)
                if not (ok[0] if isinstance(ok, tuple) else ok):
                    continue
                bands[min(int(q.l) // 10, 5)] += 1
                if q.sl:
                    placed += 1
                names.append((int(q.l), q.n))
            out[(f, c)] = (bands, placed, sorted(names))
    return out


def render(runs: list[dict], cq: dict) -> str:
    zn = db._ns()[1].zones
    name = lambda m: (zn[m] if zn and zn[m] else str(m))  # noqa: E731
    o = [f"# Route simulation 1-60, {time.strftime('%Y-%m-%d')}", "",
         "Generated by `tools/route_sim.py`; do not edit by hand. A character walks 1-60 through the addon's own",
         "routing (zone picks, available quests, best camps). XP is quests plus the kills their objectives need,",
         "so real players level faster than this (mobs on the way, rested XP, dungeons). Read it for gaps, loops",
         "and bad camps; check those in game (`docs/QA/IN_GAME_TEST_PLAN.md`, section 3).", "",
         "## Summary", "",
         "| Start | Reached | Quests | Zone changes | Boat/zeppelin trips | Grind levels | Thin levels | Hard/deadly camps | Next part at the same place |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        o.append(f"| {r['race']} {r['cls'].title()} | {r['level']} | {r['quests']} | {len(r['path']) - 1} | {r['crossings']} | "
                 f"{len(r['gaps'])} | {len(r['thin'])} | {len(r['hard'])} | {len(r['loops'])} |")
    for r in runs:
        o += ["", f"## {r['race']} {r['cls'].title()} ({'Alliance' if r['faction'] == 'A' else 'Horde'})", "",
              "Zones in order (level in → out, quests done there):", ""]
        o.append(", ".join(f"{name(z)} {a}→{b} ({n})" for z, a, b, n in r["path"]))
        if r["gaps"]:
            o += ["", "Levels with no zone of 3+ quests (grind or dungeons): " +
                  ", ".join(str(g[1]) for g in r["gaps"])]
        if r["thin"]:
            o += ["", "Levels with only one or two solo quests a zone (a good time for a dungeon): " + ", ".join(map(str, r["thin"]))]
        if r["hard"]:
            o += ["", "Quests whose best camp is above you when you take them (first 12):", ""]
            for lv, qid, qn, mob, lo, hi, fit, est in r["hard"][:12]:
                o.append(f"- level {lv}: {qn} ({qid}): {mob} {lo}-{hi}{' (estimated)' if est else ''}, {fit}")
        if r["left"]:
            big = [x for x in r["left"] if x[2] >= 3]
            if big:
                o += ["", "Zones left with 3+ at-level quests still open: " +
                      ", ".join(f"{z} at {lv} ({n})" for z, lv, n in big)]
    o += ["", "## Class quests", "",
          "Class quests each class can take, by quest level band, and how many have a giver on the map.", "",
          "| Class | 1-9 | 10-19 | 20-29 | 30-39 | 40-49 | 50-60 | Giver placed |", "|---|---|---|---|---|---|---|---|"]
    for (f, c), (bands, placed, _names) in cq.items():
        tot = sum(bands)
        o.append(f"| {c.title()} ({f}) | " + " | ".join(str(b) for b in bands) + f" | {placed}/{tot} |")
    return "\n".join(o) + "\n"


def run_all(log: bool = False) -> tuple[list[dict], dict]:
    lua, ns = db._ns()
    runs = [walk(r, f, c, m, lua, ns, log) for r, f, c, m in STARTS]
    return runs, class_quests(lua, ns)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--print", action="store_true", help="print each run's zone list")
    a = ap.parse_args()
    runs, cq = run_all(a.print)
    out = ROOT / "docs" / "QA" / "route-simulation.md"
    out.write_text(render(runs, cq), encoding="utf-8", newline="\n")
    for r in runs:
        print(f"{r['race']} {r['cls']}: level {r['level']}, {r['quests']} quests, {len(r['path']) - 1} zone changes, "
              f"{r['crossings']} sea trips, "
              f"grind levels {len(r['gaps'])}, hard camps {len(r['hard'])}, loops {len(r['loops'])}")
    print(f"Wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
