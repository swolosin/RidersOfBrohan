"""Data integrity sweep over the baked RidersOfBrohan_Data, as the game loads it (Fixes.lua included).

    uv run --directory mcp python ../tools/integrity.py            # counts and a few examples per check
    uv run --directory mcp python ../tools/integrity.py --all      # every offender

tests/run_db_tests.py runs the same checks: a check with no KNOWN entry must find nothing, and the
others may only find what KNOWN lists (each with the reason it stays). Counts before and after the
2026-12-12 fixes: docs/research/2026-12-12_data_integrity.md.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "RidersOfBrohan_Data"

# uiMap ids of whole continents: valid map positions (the arrow converts any map to world
# coordinates), just not zones. Counted on their own, not as unknown zones.
CONTINENT_MAPS = {1414: "Kalimdor", 1415: "Eastern Kingdoms"}
MAX_LEVEL = 60

# What each check may still find, and why it stays (2026-12-12). Anything else is a new defect.
KNOWN = {
    # Forever NPC ids EverlookDB's quest index names but has no record for, and QuestieDB doesn't
    # have either: no name or spot from any offline source. UNCONFIRMED.
    "giver_missing": {79963: "SoD-era paladin quest, NPC 217996", 79970: "same NPC 217996",
                      98977: "Lunar Festival elder 275609", 98983: "Lunar Festival elder 275613",
                      84211: "NPC 218236 (Winterspring/Burning Steppes chain)"},
    "finisher_missing": {79946: "NPC 217996", 79963: "NPC 217996", 84146: "NPC 218236"},
    # Required level above the quest level. The Classic ones are the game's own numbers: QuestieDB's
    # Classic quest data has the same pair (checked 2026-12-12). The Forever ones have no second source.
    "level_inverted": {**dict.fromkeys((5067, 5421, 5621, 5622, 5623, 5624, 5625, 5626, 5648, 5649, 5650, 5651,
                                        7562, 7563, 7564, 7623, 7624), "Classic: QuestieDB has the same pair"),
                       98025: "Forever, 13/15, UNCONFIRMED", 79365: "Forever, required 100: see required_above_max"},
    # A required level no character can reach hides the quest from everyone. No source gives the
    # right number, so it isn't guessed; in-game test D-INT-1 checks it. UNCONFIRMED.
    "required_above_max": {79365: "With Wind Beneath Your Wings (shaman), EverlookDB says 100"},
    # Quest items with no record: crafted, bought or given items EverlookDB had no page for and
    # QuestieDB doesn't know (Forever item ids). The objective still shows; only the name is missing.
    "quest_item_missing": {80324: "217350", 80325: "217351", 78916: "209693", 78917: "211452",
                           84548: "228691", 84549: "228693", 84550: "228692", 84551: "228690",
                           84555: "228680", 81570: "217281", 82662: "217281", 82665: "217281",
                           82083: "221363", 82656: "217268", 82657: "217268", 98830: "284660"},
    # Dwarf shaman "Call of Earth": its giver spot is in Dun Morogh (used first by the arrow), but the
    # NPC id is the Durotar one, whose only spawns are there. Forever likely cloned the NPC; UNCONFIRMED.
    "wrong_continent": {94375: "giver 5891 spawns only in Durotar; quest spot in Dun Morogh"},
    # Quest chains pointing at quests EverlookDB doesn't list: harmless (nothing to offer).
    "next_unknown": {3881: "-> 3885", 3882: "-> 3885", 3883: "-> 3885", 5128: "-> 7741"},
}


def load():
    """(lua, ns) with every file of the data addon loaded in TOC order."""
    from lupa import lua51
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    ns = lua.table()
    for line in (DATA / "RidersOfBrohan_Data.toc").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            lua.execute("return function(...) " + (DATA / line).read_text(encoding="utf-8") + "\nend")("RidersOfBrohan_Data", ns)
    return lua, ns


def _py(v):
    from lupa import lua51
    if lua51.lua_type(v) != "table":
        return v
    keys = list(v.keys())
    if keys and keys == list(range(1, len(keys) + 1)):
        return [_py(v[k]) for k in keys]
    return {k: _py(x) for k, x in v.items()}


def points(ns):
    """Every map position in the data: (where, id, [map, x, y])."""
    for qid, q in _py(ns.quests).items():
        for key in ("sl", "el"):
            if q.get(key):
                yield f"quest.{key}", qid, q[key]
    for nid, n in _py(ns.npcs).items():
        if n.get("c"):
            yield "npc.c", nid, n["c"]
        for p in n.get("sp") or []:
            yield "npc.sp", nid, p
    for iid, it in _py(ns["items"]).items():
        for o in it.get("o") or []:
            yield "item.o", iid, [o["m"], o["x"], o["y"]]
    for sid, s in _py(ns.services or {}).items():
        if s.get("c"):
            yield "service.c", sid, s["c"]
    for kind, maps in _py(ns.nodes or {}).items():
        for m, pts in (maps or {}).items():
            for p in pts or []:
                yield f"node.{kind}", m, [m, p[1], p[2]]


def duplicate_ids() -> list:
    """Ids written twice in one generated file (the second silently wins in Lua)."""
    out = []
    for f in sorted(DATA.glob("*.lua")):
        seen = set()
        for m in re.finditer(r'^(t(?:\.\w+|\["[^"]+"\])?\[\d+\])=', f.read_text(encoding="utf-8"), re.M):
            if m.group(1) in seen:
                out.append((f.name, m.group(1)))
            seen.add(m.group(1))
    return out


def cycles(graph: dict) -> list:
    """Prerequisite cycles (iterative DFS, deterministic order)."""
    color, found = {}, []
    for start in sorted(graph):
        if color.get(start):
            continue
        stack = [(start, iter(sorted(graph.get(start, ()))))]
        path = [start]
        color[start] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                path.pop()
                color[node] = 2
            elif nxt in graph and color.get(nxt) == 1:
                found.append(path[path.index(nxt):] + [nxt])
            elif nxt in graph and not color.get(nxt):
                color[nxt] = 1
                path.append(nxt)
                stack.append((nxt, iter(sorted(graph.get(nxt, ())))))
    return found


def sweep(ns) -> dict[str, list]:
    quests, npcs, items = _py(ns.quests), _py(ns.npcs), _py(ns["items"])
    zones = set(_py(ns.zones))
    cont = _py(ns.DB.CONTINENT)
    r: dict[str, list] = {}
    r["giver_missing"] = sorted(qid for qid, q in quests.items() if q.get("s") and q["s"] not in npcs)
    r["finisher_missing"] = sorted(qid for qid, q in quests.items() if q.get("e") and q["e"] not in npcs)
    r["level_inverted"] = sorted(qid for qid, q in quests.items() if q.get("l") and q.get("r") and q["r"] > q["l"])
    r["required_above_max"] = sorted(qid for qid, q in quests.items() if (q.get("r") or 0) > MAX_LEVEL or (q.get("min") or 0) > MAX_LEVEL)
    r["quest_item_missing"] = sorted({qid for qid, q in quests.items() for it in q.get("it") or [] if it[0] not in items})
    graph = {qid: set((q.get("pre") or []) + (q.get("preAny") or [])) for qid, q in quests.items()}
    r["prereq_unknown"] = sorted({qid for qid, ps in graph.items() for p in ps if p not in quests})
    r["prereq_cycle"] = cycles(graph)
    r["next_unknown"] = sorted({qid for qid, q in quests.items() for n in q.get("nx") or [] if n not in quests})
    r["duplicate_id"] = duplicate_ids()
    bad, unknown, continent = [], [], []
    for where, key, p in points(ns):
        if not (0 <= p[1] <= 100 and 0 <= p[2] <= 100):
            bad.append((where, key, p))
        if p[0] in CONTINENT_MAPS:
            continent.append((where, key, p[0]))
        elif p[0] not in zones:
            unknown.append((where, key, p[0]))
    r["coord_out_of_range"] = bad
    r["map_unknown"] = unknown
    r["map_continent"] = continent  # information, not a defect
    wrong = []
    for qid, q in quests.items():
        for spot, who in (("sl", "s"), ("el", "e")):
            p, n = q.get(spot), npcs.get(q.get(who))
            if not p or not n or not cont.get(p[0]):
                continue
            maps = {s[0] for s in n.get("sp") or []} | ({n["c"][0]} if n.get("c") else set())
            conts = {cont.get(m) for m in maps} - {None}
            if conts and cont[p[0]] not in conts:
                wrong.append(qid)
    r["wrong_continent"] = sorted(set(wrong))
    return r


INFO = {"map_continent"}


def unexpected(r: dict[str, list]) -> dict[str, list]:
    """Offenders that KNOWN doesn't list (what the DB test fails on)."""
    out = {}
    for name, found in r.items():
        if name in INFO:
            continue
        known = KNOWN.get(name, {})
        new = [x for x in found if not (isinstance(x, int) and x in known)]
        if new:
            out[name] = new
    return out


def main() -> int:
    _, ns = load()
    r = sweep(ns)
    show_all = "--all" in sys.argv
    for name, found in r.items():
        tag = " (information)" if name in INFO else ""
        print(f"{name}: {len(found)}{tag}" + (f"  {found if show_all else found[:8]}" if found else ""))
    new = unexpected(r)
    print("No unexpected findings." if not new else f"Unexpected: { {k: len(v) for k, v in new.items()} }")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
