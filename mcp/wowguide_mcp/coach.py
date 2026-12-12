"""The guide's camping, profession and class coaches, for the AI.

Loads the addon's own pure Lua (Data/Camping.lua, Data/Professions.lua, Data/ClassMilestones.lua and
the matching Modules/) next to the baked data, so the AI says exactly what `/rob camp`, `/rob prof`
and `/rob class` say in game. Reads only the synced snapshot; nothing here touches the game.
"""
from __future__ import annotations

import re

from . import db

COLOR = re.compile(r"\|c[0-9a-fA-F]{8}|\|r")

FILES = ("Data/Camping.lua", "Data/Professions.lua", "Data/ClassMilestones.lua",
         "Modules/Camp.lua", "Modules/Professions.lua", "Modules/ClassCoach.lua")
_cache: dict = {}


def _guide_dir():
    # the installed guide sits next to the installed data; otherwise the repo copy
    for base in (db.DB_DIR.parent / "RidersOfBrohan", db.REPO / "RidersOfBrohan"):
        if all((base / f).exists() for f in FILES):
            return base
    raise FileNotFoundError("RidersOfBrohan addon files not found next to the data or in the repo")


def _ns():
    lua, data = db._ns()
    if _cache.get("data") is data:
        return lua, _cache["ns"]
    ns = lua.eval("{ On = function() end }")
    base = _guide_dir()
    for f in FILES:
        lua.execute("return function(...) " + (base / f).read_text(encoding="utf-8") + "\nend")("RidersOfBrohan", ns)
    _cache.update(data=data, ns=ns)
    return lua, ns


def _texts(lst) -> list[str]:
    return [COLOR.sub("", lst[i].text) for i in range(1, len(lst) + 1)] if lst else []


def advice(snap: dict, w: dict) -> dict:
    """{camping: [...], professions: [...]} for a snapshot (get_character) and db.who()."""
    lua, ns = _ns()
    _, data = db._ns()
    profs = {k: {"rank": (v or {}).get("rank"), "max": (v or {}).get("max")} for k, v in (w.get("professions") or {}).items()}
    prof_t = lua.table_from({k: lua.table_from(v) for k, v in profs.items()})
    level = w.get("level") or 1
    xp_max = snap.get("xpMax") or 0
    rested_pct = (snap.get("rested") or 0) / xp_max * 100 if xp_max else 0
    completed = lua.table_from({int(q): True for q in w.get("completed") or []})
    who_t = lua.table_from({"class": w.get("class"), "race": w.get("race"), "faction": w.get("faction"), "level": level})
    quests = data.DB.CampingQuests(who_t, completed, w.get("mapID"), w.get("x"), w.get("y"))
    where = None
    if quests.outdoors:
        q = data.quests[quests.outdoors]
        if q and q.sl:
            npc = q.s and data.npcs[q.s]
            where = f"from {npc.n if npc else 'the camp NPC'} ({db.zone_name(q.sl[1]) or '?'} {q.sl[2]:.0f}, {q.sl[3]:.0f})"
    ctx = lua.table_from({"level": level, "class": w.get("class"), "professions": prof_t, "restedPct": rested_pct,
                          "quests": quests, "outdoorsWhere": where})
    camp = _texts(ns.Camp.Advice(ctx))
    prof = _texts(ns.Professions.Advice(lua.table_from({"level": level, "professions": prof_t})))
    cls = _texts(ns.ClassCoach.Advice(class_context(lua, ns, data, w, completed, level)))
    return {"camping": camp, "professions": prof, "class": cls,
            "note": "Camping facts: Blizzard's camping article and warcrafttavern. Profession ranks are Classic "
                    "numbers, unconfirmed for Forever. No source mentions a campfire reputation. Class "
                    "milestones are Classic levels, unconfirmed for Forever."}


def class_context(lua, ns, data, w, completed, level):
    """The ctx ClassCoach.Advice wants: class, level and DB.NamedQuests per milestone, with the giver."""
    cls = w.get("class")
    who_t = lua.table_from({"class": cls, "race": w.get("race"), "faction": w.get("faction"), "level": level})
    log = lua.table_from({int(q): True for q in w.get("in_log") or [] if q})
    status = {}
    miles = ns.ClassMilestones[cls] if cls and ns.ClassMilestones[cls] else None
    for i in range(1, (len(miles) if miles else 0) + 1):
        st = data.DB.NamedQuests(who_t, completed, log, miles[i].quests)
        if st.avail:
            q = data.quests[st.avail]
            npc = q.s and data.npcs[q.s]
            st.name = q.n
            st.where = "from " + (npc.n if npc else "your class trainer") + (
                f" ({db.zone_name(q.sl[1]) or '?'} {q.sl[2]:.0f}, {q.sl[3]:.0f})" if q.sl else "")
        status[i] = st
    return lua.table_from({"class": cls, "level": level, "status": lua.table_from(status)})
