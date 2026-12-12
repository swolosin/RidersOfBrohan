"""AI access to the baked RidersOfBrohan_Data data, through the addon's own Lua lookups.

The same files the game loads (RidersOfBrohan_Data/*.lua) are loaded here in a Lua sandbox, and the
same API.lua functions answer the questions, so the AI and the in-game addon always agree.
Nothing here touches the game. Reloaded automatically when the files are re-baked.
"""
from __future__ import annotations

import os
from pathlib import Path

from lupa import lua51

from . import game

REPO = Path(__file__).resolve().parents[2]
DB_DIR = Path(os.environ["CG_DB_DIR"]) if os.environ.get("CG_DB_DIR") else (
    game.ADDONS / "RidersOfBrohan_Data" if (game.ADDONS / "RidersOfBrohan_Data" / "API.lua").exists() else REPO / "RidersOfBrohan_Data")

FACTION = {"Alliance": "A", "Horde": "H", "A": "A", "H": "H"}
_cache: dict = {}


def _files() -> list[Path]:
    out = []
    for line in (DB_DIR / "RidersOfBrohan_Data.toc").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line.endswith(".lua"):
            out.append(DB_DIR / line)
    return out


def _ns():
    files = _files()
    stamp = max(p.stat().st_mtime for p in files)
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
    snap = game.load_character(character).get("snapshot") or {}
    prof = snap.get("profile") or {}
    return {
        "class": snap.get("class"), "race": (prof.get("raceName") or snap.get("race")),
        "faction": FACTION.get(snap.get("faction"), snap.get("faction")), "level": snap.get("level") or 1,
        "mapID": snap.get("mapID"), "x": snap.get("x"), "y": snap.get("y"),
        "professions": snap.get("professions") or {}, "completed": prof.get("completed") or [],
        "in_log": [q.get("id") for q in snap.get("quests") or [] if isinstance(q, dict)],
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
    for i in range(1, min(limit, len(hits)) + 1):
        h = hits[i]
        n = h.npc
        out.append({"npc": h.id, "name": n.n, "title": n.t, "services": _py(n.sv), "trains": n.tr, "sells": n.se,
                    "at": _loc(n.c), "distance_map_pct": None if h.dist == float("inf") else round(h.dist, 1)})
    return out


def leveling_recipes(profession: str, skill: int, limit: int = 8) -> list[dict]:
    lua, ns = _ns()
    prof = next((p for p in (ns.recipes or {}).keys() if str(p).lower().startswith(profession.lower())), None)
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
    if "xp" not in _cache:
        lua, ns = _ns()
        out = {}
        for qid, q in ns.quests.items():
            if q.xp and q.l:
                out[int(qid)] = (int(q.l), int(q.xp))
        _cache["xp"] = out
    return _cache["xp"]


def objective_spot(qid: int) -> dict | None:
    """One good place to work on a quest: the camp of what it wants killed or what drops its items,
    preferring the quest's own zone. None when our data doesn't know."""
    lua, ns = _ns()
    q = ns.quests[qid]
    if q is None:
        return None
    spots = []
    for k in _py(q.k) or []:
        n = ns.npcs[k[0]]
        if n is not None and n.c:
            spots.append(_loc(n.c))
    for it in _py(q.it) or []:
        item = ns["items"][it[0]]   # ns.items would be lupa's own method
        if item is None:
            continue
        for d in _py(item.d) or []:
            n = ns.npcs[d[0]]
            if n is not None and n.c:
                spots.append(_loc(n.c))
        for o in _py(item.o) or []:
            spots.append({"zone": zone_name(o["m"]), "mapID": o["m"], "x": o["x"], "y": o["y"]})
    spots = [s for s in spots if s and s["zone"]]
    home = {c[1] for c in (q.sl, q.el) if c}
    return next((s for s in spots if s["mapID"] in home), spots[0] if spots else None)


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


def quest_summary(qid: int) -> dict | None:
    lua, ns = _ns()
    q = ns.quests[qid]
    if q is None:
        return None
    npc = lambda i: (ns.npcs[i].n if i and ns.npcs[i] else None)  # noqa: E731
    return {"id": qid, "name": q.n, "level": q.l, "min_level": q.min, "xp": q.xp, "class": _py(q.c),
            "giver": npc(q.s), "start": _loc(q.sl), "turn_in_to": npc(q.e), "end": _loc(q.el),
            "kill": [{"npc": k[0], "name": npc(k[0]), "count": k[1]} for k in _py(q.k) or []],
            "items": [{"item": it[0], "name": ns.DB.ItemName(it[0]), "count": it[1]} for it in _py(q.it) or []],
            "goal": q.g, "dungeon": bool(q.im), "previous": _py(q.pre), "next": _py(q.nx),
            "repeatable": bool(q.rep), "category": q.cat, "starts_from_item": start_item(qid)}
