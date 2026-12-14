"""AI access to the baked RidersOfBrohan_Data data, through the addon's own Lua lookups.

The same files the game loads (RidersOfBrohan_Data/*.lua) are loaded here in a Lua sandbox, and the
same API.lua functions answer the questions, so the AI and the in-game addon always agree.
Nothing here touches the game. Reloaded automatically when the files are re-baked.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from lupa import lua51

from . import game

REPO = Path(__file__).resolve().parents[2]
DB_DIR = Path(os.environ["CG_DB_DIR"]) if os.environ.get("CG_DB_DIR") else (
    game.ADDONS / "RidersOfBrohan_Data" if (game.ADDONS / "RidersOfBrohan_Data" / "API.lua").exists() else REPO / "RidersOfBrohan_Data")

FACTION = {"Alliance": "A", "Horde": "H", "A": "A", "H": "H"}
_cache: dict = {}
_build = threading.Lock()
CHECK_EVERY = 1.0  # seconds between looks at the files' times (a lookup can call _ns() thousands of times)


def _files() -> list[Path]:
    out = []
    for line in (DB_DIR / "RidersOfBrohan_Data.toc").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line.endswith(".lua"):
            out.append(DB_DIR / line)
    return out


def _ns():
    """The loaded data, reloaded when the files are re-baked (checked at most once a second)."""
    if "lua" in _cache and time.monotonic() - _cache.get("checked", 0.0) < CHECK_EVERY:
        return _cache["lua"], _cache["ns"]
    with _build:
        files = _files()
        stamp = max(p.stat().st_mtime for p in files)
        _cache["checked"] = time.monotonic()
        if _cache.get("stamp") == stamp:
            return _cache["lua"], _cache["ns"]
        lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        ns = lua.table()
        for p in files:
            lua.execute("return function(...) " + p.read_text(encoding="utf-8") + "\nend")("RidersOfBrohan_Data", ns)
        _cache.update(stamp=stamp, lua=lua, ns=ns)
        return lua, ns


def _py(v, depth=0):
    """Lua table -> Python (lists for 1..n tables)."""
    if depth > 8 or not hasattr(v, "items") or isinstance(v, (str, bytes)):
        return v
    items = list(v.items())
    keys = [k for k, _ in items]
    if keys and keys == list(range(1, len(keys) + 1)):
        return [_py(x, depth + 1) for _, x in items]
    return {k: _py(x, depth + 1) for k, x in items}


def zone_name(map_id) -> str | None:
    _, ns = _ns()
    z = ns.zones
    return z[map_id] if z is not None and map_id is not None else None


def zone_id(name: str) -> int | None:
    _, ns = _ns()
    name = name.strip().lower()
    for k, v in (ns.zones or {}).items():
        if str(v).lower() == name:
            return int(k)
    for k, v in (ns.zones or {}).items():
        if str(v).lower().startswith(name):
            return int(k)
    return None


def who(character: str | None = None) -> dict:
    """The player as the lookups need it, from the latest /rob sync."""
    c = game.load_character(character)
    snap = c.get("snapshot") or {}
    prof = snap.get("profile") or {}
    return {
        "class": snap.get("class"), "race": (prof.get("raceName") or snap.get("race")),
        "faction": FACTION.get(snap.get("faction"), snap.get("faction")), "level": snap.get("level") or 1,
        "mapID": snap.get("mapID"), "x": snap.get("x"), "y": snap.get("y"),
        "professions": snap.get("professions") or {}, "completed": prof.get("completed") or [],
        "in_log": [q.get("id") for q in snap.get("quests") or [] if isinstance(q, dict)],
        "wrong_spots": c.get("wrong_spots") or [], "xp": snap.get("xp"), "xpMax": snap.get("xpMax"),
    }


def _loc(c) -> dict | None:
    if not c:
        return None
    c = _py(c)
    return {"zone": zone_name(c[0]), "mapID": c[0], "x": c[1], "y": c[2]}


# ---------------------------------------------------------------------------------- queries
def find_service(query: str, faction: str, zone: str | None = None, x: float | None = None,
                 y: float | None = None, limit: int = 5) -> list[dict]:
    lua, ns = _ns()
    map_id = zone_id(zone) if zone else None
    hits = ns.DB.FindService(query, FACTION.get(faction, faction), map_id, x, y)
    out = []
    for i in range(1, len(hits) + 1):
        h = hits[i]
        n = h.npc
        out.append({"npc": h.id, "name": n.n, "title": n.t, "services": _py(n.sv), "trains": n.tr, "sells": n.se,
                    "at": _loc(n.c), "distance_map_pct": None if h.dist == float("inf") else round(h.dist, 1)})
    if map_id and x is None:   # a zone without a position: that zone's NPCs first (DB.FindService only sorts by distance)
        out.sort(key=lambda r: (r["at"] or {}).get("mapID") != map_id)
    return out[:limit]


def leveling_recipes(profession: str, skill: int, limit: int = 8) -> list[dict]:
    lua, ns = _ns()
    prof = next((p for p in (ns.recipes or {}) if str(p).lower().startswith(profession.lower())), None)
    if not prof:
        return []
    res = ns.DB.LevelingRecipes(prof, skill, None, limit)
    out = []
    for i in range(1, len(res) + 1):
        r = res[i]
        rec = r.rec
        out.append({"spell": r.id, "name": rec.n, "color": r.color, "skill": _py(rec.s),
                    "reagents": [{"item": re[0], "name": ns.DB.ItemName(re[0]), "count": re[1]} for re in _py(rec.re) or []],
                    "learn": ns.DB.RecipeSource(rec), "train_cost_copper": rec.tc, "recipe_item": rec.ri})
    return out


def gathering_spots(zone: str, kind: str, skill: int, limit: int = 6) -> list[dict]:
    """Densest areas of gatherable nodes in a zone (kind = herb or mine), like the in-game map layer."""
    lua, ns = _ns()
    map_id = zone_id(zone)
    if not map_id or not ns.nodes:
        return []
    nodes = ns.nodes[kind] and ns.nodes[kind][map_id]
    if not nodes:
        return []
    spots = _focus().Hotspots(nodes, lua.table_from({kind: skill}), limit)
    return [{"x": round(h.x, 1), "y": round(h.y, 1), "nodes": h.count, "score": round(h.score, 1), "has": h.label}
            for h in (spots[i] for i in range(1, len(spots) + 1))]


def _focus():
    """The guide addon's hotspot maths (Modules/Focus.lua + Data/Gathering.lua) in this runtime."""
    lua, ns = _ns()
    if _cache.get("focus_for") is lua:
        return _cache["focus"]
    g = lua.table()
    for rel in ("Data/Gathering.lua", "Modules/Focus.lua"):
        src = (REPO / "RidersOfBrohan" / rel).read_text(encoding="utf-8")
        lua.execute("return function(...) " + src + "\nend")("RidersOfBrohan", g)
    _cache.update(focus_for=lua, focus=g.Focus)
    return g.Focus


def dungeons_for(w: dict) -> list[str]:
    """Dungeons whose best range fits this character, as /rob dungeons lists them."""
    lua, _ = _ns()
    g = lua.table()
    src = (REPO / "RidersOfBrohan" / "Data" / "Dungeons.lua").read_text(encoding="utf-8")
    lua.execute("return function(...) " + src + "\nend")("RidersOfBrohan", g)
    faction = {"A": "Alliance", "H": "Horde"}.get(w.get("faction"), w.get("faction"))
    return [f"{d.name} (best {d.best[1]}-{d.best[2]}, {d.where})" for d in g.DungeonsForLevel(w.get("level") or 1, faction).values()]


def available_quests(w: dict, zone: str | None = None, above: int = 3, limit: int = 40) -> list[dict]:
    """Quests this character can pick up now (faction/class/race/level/prerequisites), optionally one zone."""
    lua, ns = _ns()
    completed = lua.table_from({int(q): True for q in w["completed"]})
    in_log = lua.table_from({int(q): True for q in w["in_log"] if q})
    who_t = lua.table_from({"class": w["class"], "race": w["race"], "faction": w["faction"], "level": w["level"]})
    ids = ns.DB.Available(who_t, completed, in_log, lua.table_from({"above": above}))
    map_id = zone_id(zone) if zone else None
    out = []
    for i in range(1, len(ids) + 1):
        q = ns.quests[ids[i]]
        start = _py(q.sl)
        if map_id and not (start and start[0] == map_id):
            continue
        out.append(quest_summary(ids[i]))
        if len(out) >= limit:
            break
    return out


def undecided_at_stops(w: dict, waypoints: list[dict], skip: dict, radius: float = 6.0) -> list[dict]:
    """Pick-up-able quests whose giver is within `radius` map % of a stop and that the plan neither
    uses nor skips. Dungeon quests and ones 6+ levels below the player are left out."""
    used = {int(i) for i in skip}
    stops: dict[str, list[tuple[float, float]]] = {}
    for p in waypoints:
        for key in ("pickup", "done", "turnin"):
            v = p.get(key)
            used |= {int(i) for i in (v if isinstance(v, list) else [v] if v is not None else [])}
        if p.get("x") is not None and p.get("y") is not None:
            stops.setdefault(p["zone"], []).append((float(p["x"]), float(p["y"])))
    out = []
    for zone, pts in stops.items():
        for q in available_quests(w, zone, limit=200):
            s = q["start"]
            if q["id"] in used or q["dungeon"] or (q["level"] or 99) <= w["level"] - 6 or not s:
                continue
            if any(((s["x"] - x) ** 2 + (s["y"] - y) ** 2) ** 0.5 <= radius for x, y in pts):
                out.append(q)
    return sorted(out, key=lambda q: -(q["xp"] or 0))


def quest_xp_all() -> dict[int, tuple[int, int]]:
    """{questID: (quest level, full XP)} from the baked Forever data (EverlookDB)."""
    lua, ns = _ns()
    if _cache.get("xp_stamp") != _cache.get("stamp") or "xp" not in _cache:  # rebuilt after a re-bake
        out = {}
        for qid, q in ns.quests.items():
            if q.xp and q.l:
                out[int(qid)] = (int(q.l), int(q.xp))
        _cache.update(xp=out, xp_stamp=_cache.get("stamp"))
    return _cache["xp"]


def _who_t(lua, w: dict | None):
    if not w:
        return None
    return lua.table_from({"class": w.get("class"), "race": w.get("race"), "faction": w.get("faction"), "level": w.get("level")})


def _spot(s) -> dict:
    lv = None
    if s.lo:
        lv = f"{int(s.lo)}-{int(s.hi)}" if s.hi and s.hi != s.lo else str(int(s.lo))
    return {"zone": zone_name(s.map), "mapID": s.map, "x": s.x, "y": s.y, "what": s.name, "how": s.kind,
            "mob_level": lv, "level_estimated": s.est or None, "fit": s.fit, "elite": bool(s.elite), "camp_size": s.size}


def objective_spots(qid: int, w: dict | None = None, limit: int = 4) -> list[dict]:
    """Where to work on a quest, best first for this character's level (the addon's DB.BestSpot):
    every camp of every mob it wants killed or that drops its items, scored by level fit, elite,
    drop chance and camp size. fit = gray/easy/even/hard/deadly for w's level ("unknown" without w).
    A camp the player marked with /rob wrong (w["wrong_spots"]) carries reported_wrong and goes last,
    the same spots the in-game arrow leaves out."""
    lua, ns = _ns()
    q = ns.quests[qid]
    if q is None:
        return []
    _, spots = ns.DB.BestSpot(q, _who_t(lua, w))
    out = [s for s in (_spot(s) for s in spots.values()) if s["zone"]]
    reports = (w or {}).get("wrong_spots") or []
    if reports:
        for s in out:
            hit = wrong_near(reports, qid, "objective", s["mapID"], s["x"], s["y"])
            if hit:
                s["reported_wrong"] = hit
        out.sort(key=lambda s: "reported_wrong" in s)  # stable: best-first order kept within each group
    return out[:limit]


# ---------------------------------------------------------------------------------- /rob wrong
def _wrong():
    """The guide addon's WrongSpots.lua (the 40-yard test the arrow uses) in this runtime."""
    lua, _ = _ns()
    if _cache.get("wrong_for") is lua:
        return lua, _cache["wrong"]
    g = lua.table()
    src = (REPO / "RidersOfBrohan" / "Modules" / "WrongSpots.lua").read_text(encoding="utf-8")
    lua.execute("return function(...) " + src + "\nend")("RidersOfBrohan", g)
    _cache.update(wrong_for=lua, wrong=g.WrongSpots)
    return lua, g.WrongSpots


_REPORT_KEYS = ("questID", "kind", "mapID", "x", "y", "mapW", "mapH")


def wrong_near(reports: list[dict], qid: int | None, kind: str | None, map_id, x, y) -> dict | None:
    """The newest /rob wrong report for this quest (None = a report with no quest) and kind (None = any)
    within 40 yards of map_id x, y (map percent), as a short dict for the AI: kind, note, when,
    yards. Same WrongSpots.Match the arrow uses."""
    if not reports or map_id is None or x is None or y is None:
        return None
    lua, W = _wrong()
    lst = lua.table_from([lua.table_from({k: r[k] for k in _REPORT_KEYS if r.get(k) is not None}) for r in reports])
    got = W.Match(lst, int(qid) if qid is not None else None, kind, int(map_id), float(x), float(y))
    if not isinstance(got, tuple):  # nil: no report near
        return None
    _, d, i = got
    r = reports[int(i) - 1]
    return {"kind": r.get("kind"), "note": r.get("note"), "reported": _when(r.get("time")), "yards_from_report": round(float(d))}


def _when(t) -> str | None:
    return time.strftime("%Y-%m-%d", time.localtime(t)) if isinstance(t, (int, float)) and t > 0 else None


def wrong_spot_rows(reports: list[dict], quest_id: int | None = None) -> list[dict]:
    """/rob wrong reports for the AI, newest first: quest (id + name), what kind of spot, where, the
    NPC / mob, the player's note, when, how far the player stood from it, addon version."""
    _, ns = _ns()
    rows = []
    for r in reversed(reports or []):
        qid = r.get("questID")
        if quest_id is not None and qid != quest_id:
            continue
        q = ns.quests[qid] if isinstance(qid, int) else None
        rows.append({"quest_id": qid, "quest": q.n if q is not None else None, "kind": r.get("kind"),
                     "zone": zone_name(r.get("mapID")) or r.get("zone"), "mapID": r.get("mapID"), "x": r.get("x"), "y": r.get("y"),
                     "npc_id": r.get("npcID"), "what": r.get("what"), "note": r.get("note"), "reported": _when(r.get("time")),
                     "player_yards_away": r.get("distance"), "player_level": r.get("level"), "faction": r.get("faction"),
                     "addon_version": r.get("version"), "plan_step": r.get("key") if r.get("kind") == "plan" else None})
        rows[-1] = {k: v for k, v in rows[-1].items() if v is not None}
    return rows


def wrong_spot_warnings(waypoints: list[dict], reports: list[dict]) -> list[str]:
    """Plan waypoints within 40 yards of a spot the player marked wrong for the same quest (any kind;
    a step with no quest matches reports with no quest)."""
    out = []
    if not reports:
        return out
    for i, wp in enumerate(waypoints, 1):
        pk = wp.get("pickup")
        qids = [wp.get("done"), wp.get("turnin"), *(pk if isinstance(pk, (list, tuple)) else [pk])]
        qids = [int(q) for q in qids if q is not None] or [None]
        try:
            map_id = zone_id(str(wp.get("zone") or ""))
        except Exception:  # noqa: BLE001 - no baked zones: nothing to compare
            map_id = None
        for q in qids:
            hit = wrong_near(reports, q, None, map_id, wp.get("x"), wp.get("y"))
            if hit:
                who = f"quest {q}" if q is not None else "this spot"
                out.append(f"waypoint {i} ({wp.get('title')!r}) is {hit['yards_from_report']} yards from where the player marked the "
                           f"{hit['kind']} of {who} wrong ({hit['reported'] or 'date unknown'}"
                           + (f": {hit['note']!r}" if hit.get("note") else "") + "). Pick another camp or spawn (quest_spots), "
                           "or keep it only with a newer Forever source, and suggest the player report a data fix.")
                break
    return out


def objective_spot(qid: int, w: dict | None = None) -> dict | None:
    """The best place to work on a quest for this character (see objective_spots). None when our data
    doesn't know."""
    got = objective_spots(qid, w, 1)
    return got[0] if got else None


def quest_kind(qid: int) -> str | None:
    """dungeon (needs a group in the instance), group (only through elites), kill, collect, delivery, talk."""
    _, ns = _ns()
    q = ns.quests[qid]
    return ns.DB.QuestKind(q) if q is not None else None


def returns_here(qid: int, w: dict) -> list[int]:
    """Follow-ups of qid whose work is at the same place as qid's: after handing qid in, the player
    goes straight back out there."""
    lua, ns = _ns()
    return [int(i) for i in ns.DB.ReturnsHere(qid, _who_t(lua, w)).values()]


def same_area_groups(ids: list[int], w: dict) -> list[list[int]]:
    """Quests grouped by where their work is (biggest group first): pick up a whole group before going."""
    lua, ns = _ns()
    groups = ns.DB.GroupByArea(lua.table_from([int(i) for i in ids]), _who_t(lua, w))
    return [[int(i) for i in g.ids.values()] for g in groups.values()]


def zone_overview(w: dict, limit: int = 6) -> list[dict]:
    """Zones with the most solo questing for this character now (quests from level-1 to level+2,
    gray ones left out), counted where the work is, best first from the zone they're in (staying
    beats moving, another continent counts less). group/dungeon = quests there that need a group."""
    lua, ns = _ns()
    completed = lua.table_from({int(q): True for q in w.get("completed") or []})
    in_log = lua.table_from({int(q): True for q in w.get("in_log") or [] if q})
    rows = ns.DB.ZoneOverview(_who_t(lua, w), completed, in_log, w.get("mapID"))
    out = []
    for z in list(rows.values())[:limit]:
        out.append({"zone": zone_name(z.map), "mapID": z.map, "solo_quests": z.quests, "xp": z.xp,
                    "quest_levels": f"{int(z.low)}-{int(z.high)}" if z.high else None,
                    "group_quests": z.group, "dungeon_quests": z.dungeon})
        if z.thin:
            out[-1]["thin"] = True
    return out


def start_item(qid: int) -> dict | None:
    """Set when a quest starts from a looted item: nobody gives it out, the "giver" only takes it back."""
    lua, ns = _ns()
    q = ns.quests[qid]
    got = ns.DB.StartItem(q) if q is not None else None
    if not got:
        return None
    item, drops = got
    npcs = [(d[1], ns.npcs[d[1]]) for d in drops.values()]
    return {"item": item, "dropped_by": [{"npc": i, "name": n.n, "at": _loc(n.c)} for i, n in npcs if n is not None][:4]}


def item_start_pickups(waypoints: list[dict]) -> list[str]:
    """Warnings for pickup steps that send the player to an NPC for a quest that starts from a drop."""
    out = []
    for p in waypoints:
        v = p.get("pickup")
        for i in (v if isinstance(v, list) else [v] if v is not None else []):
            s = start_item(int(i))
            if not s:
                continue
            near = [d for d in s["dropped_by"] if d["at"] and d["at"]["zone"] == p.get("zone") and p.get("x") is not None
                    and ((d["at"]["x"] - p["x"]) ** 2 + (d["at"]["y"] - p["y"]) ** 2) ** 0.5 <= 8]
            if not near:
                who = ", ".join(f"{d['name']} at {d['at']}" for d in s["dropped_by"]) or f"item {s['item']}"
                out.append(f"- quest {i} starts from a looted item, no NPC gives it. Put the pickup step at: {who}")
    return out


def dungeon_steps(waypoints: list[dict]) -> list[str]:
    """Warnings for steps that pick up or work on a dungeon quest: the arrow can't lead into a dungeon."""
    _, ns = _ns()
    out = []
    for w in waypoints:
        ids = w.get("pickup") or w.get("done") or []
        for i in ids if isinstance(ids, list) else [ids]:
            q = ns.quests[int(i)]
            if q is not None and q.im and (q.k or q.it or q.s == q.e):
                out.append(f"- quest {i} {q.n!r} is a dungeon quest: it needs a group. Leave it out (mention it in "
                           "tips) unless the player said they have one.")
    return out


def _mob_level(npc_id) -> str | None:
    _, ns = _ns()
    lvl = ns.npcLevels[npc_id] if ns.npcLevels is not None else None
    if lvl is None:
        return None
    lo, hi, rank = lvl[1], lvl[2], lvl[3]
    txt = f"{lo}-{hi}" if hi != lo else str(lo)
    return txt + {1: " elite", 2: " rare elite", 3: " boss", 4: " rare"}.get(rank, "")


def quest_summary(qid: int, w: dict | None = None) -> dict | None:
    """Quest facts. With w (a character), also the best spot for their level and follow-ups that
    send them straight back to the same place."""
    lua, ns = _ns()
    q = ns.quests[qid]
    if q is None:
        return None
    npc = lambda i: (ns.npcs[i].n if i and ns.npcs[i] else None)  # noqa: E731
    extra = {}
    if w:
        extra = {"best_spot": objective_spot(qid, w), "next_part_returns_here": returns_here(qid, w)}
    reports = (w or {}).get("wrong_spots") or []
    start, end = _loc(q.sl), _loc(q.el)
    for loc, kind in ((start, "giver"), (end, "turnin")):
        hit = loc and wrong_near(reports, qid, kind, loc["mapID"], loc["x"], loc["y"])
        if hit:
            loc["reported_wrong"] = hit
    mine = wrong_spot_rows(reports, qid)
    if mine:
        extra["wrong_spot_reports"] = mine
    return extra | {"id": qid, "kind": ns.DB.QuestKind(q), "name": q.n, "level": q.l, "min_level": q.min, "xp": q.xp, "class": _py(q.c),
            "giver": npc(q.s), "start": start, "turn_in_to": npc(q.e), "end": end,
            "kill": [{"npc": k[0], "name": npc(k[0]), "count": k[1], "mob_level": _mob_level(k[0])} for k in _py(q.k) or []],
            "items": [{"item": it[0], "name": ns.DB.ItemName(it[0]), "count": it[1]} for it in _py(q.it) or []],
            "goal": q.g, "dungeon": bool(q.im), "previous": _py(q.pre), "previous_any_one": _py(q.preAny), "pick_one_of": _py(q.ex), "next": _py(q.nx),
            "repeatable": bool(q.rep), "category": q.cat, "starts_from_item": start_item(qid),
            "new_in_forever": bool(ns.DB.NewInForever(q))}


def keep_reason(item_id: int, w: dict | None) -> tuple[str, str] | None:
    """Why the addon would refuse to vendor this item for this character (same DB.KeepReason the
    in-game auto-sell uses): ("quest"|"recipe", text) or None."""
    lua, ns = _ns()
    w = w or {}
    profs = {k: (v or {}).get("rank") for k, v in (w.get("professions") or {}).items()
             if isinstance(v, dict) and (v or {}).get("rank") is not None}
    ctx = lua.table_from({
        "profs": lua.table_from(profs),
        "inLog": lua.table_from({int(q): True for q in w.get("in_log") or [] if q}),
        "completed": lua.table_from({int(q): True for q in w.get("completed") or [] if q}),
    })
    res = lua.eval("function(DB, id, ctx) local k, t = DB.KeepReason(id, ctx); return {k, t} end")(ns.DB, int(item_id), ctx)
    return (res[1], res[2]) if res and res[1] else None


def sell_plan_conflicts(sell_plan: dict, w: dict | None) -> list[str]:
    """sell_plan entries marked vendor that the addon will keep anyway, with the reason."""
    out = []
    for k, v in (sell_plan or {}).items():
        if not (isinstance(v, dict) and v.get("vendor")):
            continue
        try:
            r = keep_reason(int(k), w)
        except Exception:  # noqa: BLE001 - no baked data
            return out
        if r:
            out.append(f"item {k} is marked vendor but the addon keeps it ({r[1]}). Use keep or post instead.")
    return out


def quest_story(qid: int, w: dict | None = None, journal: dict | None = None) -> dict | None:
    """A quest's chain as this character plays it (the addon's DB.Chain: part N of M, the quests
    before it, the ones after) plus what the player's quest journal kept for each step: the quest
    text they read in game, the objective, who gave it, where, at what level, when they accepted
    and handed it in. journal = RidersOfBrohanCharDB.journal from the last /rob sync."""
    lua, ns = _ns()
    q = ns.quests[qid]
    journal = journal or {}
    jget = lambda i: journal.get(i) or journal.get(str(i)) or {}  # noqa: E731
    if q is None and not jget(qid):
        return None
    done = {int(i): True for i in (w or {}).get("completed") or [] if i}
    chain = ns.DB.Chain(qid, _who_t(lua, w) if w else None, lua.table_from(done)) if q is not None else None

    def step(i):
        qq = ns.quests[i]
        e = jget(i)
        return {"id": i, "name": e.get("t") or (qq.n if qq is not None else None), "level": qq.l if qq is not None else None,
                "goal": e.get("o") or (qq.g if qq is not None else None), "quest_text": e.get("x"),
                "completion_text": e.get("r"), "giver": e.get("g"), "zone": e.get("z"), "player_level": e.get("lv"),
                "accepted": e.get("a"), "handed_in": e.get("d"),
                "done": (i in done) or bool(e.get("d")), "read_in_game": bool(e.get("x"))}
    before = [step(i) for i in _py(chain.before) or []] if chain is not None else []
    after = [step(i) for i in _py(chain.after) or []] if chain is not None else []
    return {"quest": step(qid), "part": chain.pos if chain is not None else 1, "of": chain.total if chain is not None else 1,
            "before": before, "after": after,
            "note": "quest_text is what the player read in game; steps without it were done before the journal existed "
                    "or by another character. Tell the story in your own words."}


# ---------------------------------------------------------------------------------- name search
KINDS = ("quest", "npc", "item", "recipe", "zone")


def _index() -> list[tuple[str, str, int | str, dict]]:
    """(lowercase name, kind, id, facts) for everything with a name, built once per bake."""
    lua, ns = _ns()
    if _cache.get("index_stamp") == _cache.get("stamp") and "index" in _cache:
        return _cache["index"]
    rows: list[tuple[str, str, int | str, dict]] = []

    def each(t):
        return list(t.items()) if t is not None else []

    for qid, q in each(ns["quests"]):
        if q.n:
            rows.append((str(q.n).lower(), "quest", int(qid), {"name": q.n, "level": q.l, "min_level": q.min,
                         "faction": q.f, "giver_at": _loc(q.sl), "dungeon": bool(q.im) or None}))
    services = ns["services"]
    for nid, n in each(ns["npcs"]):
        if n.n:
            s = services[nid] if services is not None else None
            rows.append((str(n.n).lower(), "npc", int(nid), {"name": n.n, "at": _loc(n.c), "level": _mob_level(nid),
                         "title": s.t if s else None, "services": _py(s.sv) if s else None}))
    seen = set()
    for nid, s in each(services):
        if s.n and ns["npcs"][nid] is None:   # trainers and vendors with no spawn record
            rows.append((str(s.n).lower(), "npc", int(nid), {"name": s.n, "at": _loc(s.c), "title": s.t,
                         "services": _py(s.sv), "faction": _py(s.f)}))
    for iid, it in each(ns["items"]):
        if it.n:
            seen.add(int(iid))
            rows.append((str(it.n).lower(), "item", int(iid), {"name": it.n}))
    for iid, name in each(ns["itemNames"]):
        if int(iid) not in seen and name:
            rows.append((str(name).lower(), "item", int(iid), {"name": name}))
    for prof, recipes in each(ns["recipes"]):
        for rid, r in each(recipes):
            if r.n:
                rows.append((str(r.n).lower(), "recipe", int(rid), {"name": r.n, "profession": prof,
                             "skill": _py(r.s), "learn_from": r.src, "creates_item": r.cr}))
    for mid, name in each(ns["zones"]):
        rows.append((str(name).lower(), "zone", int(mid), {"name": name}))
    _cache.update(index=rows, index_stamp=_cache.get("stamp"))
    return rows


def search(query: str, kind: str | None = None, limit: int = 25) -> list[dict]:
    """Everything in the baked Forever data whose name has all the words of `query` (any order,
    any case). Exact names first, then names that start with the query, then the rest."""
    words = [w for w in query.lower().replace("'", " ").split() if w]
    if not words:
        return []
    q = " ".join(words)
    hits = []
    for name, k, ident, facts in _index():
        if kind and k != kind:
            continue
        flat = name.replace("'", " ")
        if all(w in flat for w in words):
            rank = 0 if flat == q else 1 if flat.startswith(q) else 2
            hits.append((rank, len(name), name, k, ident, facts))
    hits.sort(key=lambda h: h[:3])
    return [{"kind": k, "id": ident, **{f: v for f, v in facts.items() if v not in (None, [], {})}}
            for _, _, _, k, ident, facts in hits[:limit]]
