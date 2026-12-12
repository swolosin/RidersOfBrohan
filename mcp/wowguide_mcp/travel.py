"""The guide's travel planner (`/rob travel`) for the AI.

Loads the addon's own Modules/Logistics.lua and calls the same pure functions (L.Travel, L.TravelLines,
L.FromRect) with the same speeds (L.TRAVEL), so the AI's answer is the one the game gives. Reads only the
synced snapshot (profile.logistics.travel, written on /rob sync): the player's position, the flight nodes
they know and the inn, all in world yards, plus each zone's world corners to place a destination.
The assumptions and what is UNCONFIRMED: docs/ARCHITECTURE.md, "Travel planner".
"""
from __future__ import annotations

import time

from . import coach, db

_cache: dict = {}
NOTE = ("Times are estimates from L.TRAVEL (Modules/Logistics.lua): straight lines, no roads or terrain. Flight "
        "speed, its detour factor and overhead are our guesses (UNCONFIRMED for Forever); flight uses only the nodes "
        "the player knows and assumes they connect. No boat or zeppelin data: another continent is timed only by "
        "hearthstone (why_not_timed says why when even that can't be). The hearthstone cooldown is as of the sync, counted down since.")


def _L():
    """Logistics.lua in the data runtime (reloaded with it)."""
    lua, _ = db._ns()
    if _cache.get("lua") is lua:
        return lua, _cache["L"]
    ns = lua.eval("{ On = function() end }")
    src = (coach._guide_dir() / "Modules" / "Logistics.lua").read_text(encoding="utf-8")
    lua.execute("return function(...) " + src + "\nend")("RidersOfBrohan", ns)
    _cache.update(lua=lua, L=ns.Logistics)
    return lua, ns.Logistics


def assumptions() -> dict:
    """L.TRAVEL as a dict: the numbers both sides use."""
    _, L = _L()
    return dict(L.TRAVEL.items())


def _rows(v) -> list[dict]:
    if isinstance(v, dict):  # an empty Lua table, or one the reader kept as a dict
        v = [v[k] for k in sorted(v, key=lambda k: (not isinstance(k, int), k))]
    return [r for r in v or [] if isinstance(r, dict)]


def profile(snap: dict) -> dict | None:
    t = (((snap.get("profile") or {}).get("logistics") or {}).get("travel"))
    return t if isinstance(t, dict) and not t.get("error") else None


def destination(w: dict, snap: dict, zone: str | None, x: float | None, y: float | None,
                quest_id: int | None) -> dict:
    """{mapID, zone, x, y (map %), what}. A quest resolves to where the player goes next for it: the turn-in
    when it's complete, the camp for their level (else the turn-in) when it's in the log, else the giver."""
    if quest_id is not None:
        q = db.quest_summary(int(quest_id), w)
        if q is None:
            raise ValueError(f"No quest {quest_id} in the data.")
        log = {e.get("id"): e for e in _rows(snap.get("quests"))}
        mine = log.get(int(quest_id))
        if mine and mine.get("complete"):
            loc, what = q.get("end"), "turn-in"
        elif mine:
            loc, what = q.get("best_spot") or q.get("end"), "objective" if q.get("best_spot") else "turn-in"
        else:
            loc, what = q.get("start"), "quest giver"
        if not loc:
            raise ValueError(f"Our data has no {what} position for quest {quest_id}.")
        return {"mapID": loc["mapID"], "zone": loc.get("zone") or db.zone_name(loc["mapID"]), "x": loc["x"], "y": loc["y"],
                "what": f"{q['name']} ({what})"}
    if not zone or x is None or y is None:
        raise ValueError("Give a zone with x and y (map percent), or a quest_id.")
    map_id = db.zone_id(zone)
    if map_id is None:
        raise ValueError(f"Unknown zone {zone!r}.")
    return {"mapID": map_id, "zone": db.zone_name(map_id), "x": float(x), "y": float(y), "what": f"{db.zone_name(map_id)} {x}, {y}"}


def _node(n) -> dict | None:
    if n is None:
        return None
    return {k: n[k] for k in ("n", "zone", "mx", "my") if n[k] is not None} or None


def _option(o) -> dict:
    out = {"how": o.how, "minutes": round(o.seconds / 60, 1)}
    if o.how == "flight":
        out |= {"from": _node(o["from"]), "to": _node(o.to)}
    elif o.how == "hearth":
        out |= {"inn": _node(o.bind), "cooldown_minutes": round(o.cooldown / 60, 1), "ready": o.cooldown <= 0,
                "then": o.after.how}
        if o.after.how == "flight":
            out |= {"then_from": _node(o.after["from"]), "then_to": _node(o.after.to)}
    return out


def plan(snap: dict, w: dict, zone: str | None = None, x: float | None = None, y: float | None = None,
         quest_id: int | None = None, now: float | None = None) -> dict:
    """The travel comparison for a synced character (get_character's snapshot and db.who())."""
    t = profile(snap)
    if t is None:
        raise ValueError("This sync has no travel data: update the addon, then have the player type /rob sync.")
    here = t.get("here")
    if not isinstance(here, dict):
        raise ValueError("The player had no position at the last sync (inside an instance?). /rob sync outside.")
    dest = destination(w, snap, zone, x, y, quest_id)
    rect = next((r for r in _rows(t.get("rects")) if r.get("m") == dest["mapID"]), None)
    if rect is None:
        raise ValueError(f"No world position for {dest['zone']} in the sync (the addon records the zones it knows).")
    lua, L = _L()
    tc, tx, ty = L.FromRect(lua.table_from(rect), dest["x"] / 100, dest["y"] / 100)
    nodes = lua.table_from([lua.table_from(n) for n in _rows(t.get("nodes"))])
    bind = t.get("bind") if isinstance(t.get("bind"), dict) else None
    cd = None
    if t.get("hasHearth"):
        at = t.get("at") or snap.get("time")
        age = max(0.0, (now or time.time()) - float(at)) if at else 0.0
        cd = max(0.0, float(t.get("hearthCooldown") or 0) - age)
    opts = lua.table_from({k: v for k, v in {"speed": t.get("speed"), "nodes": nodes,
                                             "bind": lua.table_from(bind) if bind else None, "hearth": cd}.items() if v is not None})
    r = L.Travel(here.get("c"), here.get("x"), here.get("y"), tc, tx, ty, opts)
    mounted = bool(t.get("mounted"))
    options = [_option(r.options[i]) for i in range(1, len(r.options) + 1)]
    lines = L.TravelLines(r, mounted)
    why = L.HearthWhyText(r)
    return {
        "to": dest, "yards": round(r.yards) if r.yards else None, "other_continent": bool(r.crossing),
        "best": _option(r.best) if r.best else None,
        "saves_minutes": round(r.saves / 60, 1) if r.saves else None,
        "options": options,
        "inn_known_by_name_only": bool(r.hearthNoPos), "no_flight_paths_known_there": bool(r.noFlights),
        # another continent with nothing timed: why the hearthstone can't be counted (the same words as /rob travel)
        "why_not_timed": why if r.crossing and not r.best and why else None,
        "hearth_unavailable": r.hearthWhy,
        "ground_speed": t.get("speed"), "mounted_speed_seen": mounted,
        "hearth": {"inn": (bind or {}).get("n"), "spot_from": (bind or {}).get("how"),
                   "cooldown_minutes": round(cd / 60, 1) if cd is not None else None,
                   "in_bags": bool(t.get("hasHearth"))},
        "lines": [coach.COLOR.sub("", lines[i]) for i in range(1, len(lines) + 1)],
        "assumptions": assumptions(), "note": NOTE,
    }
