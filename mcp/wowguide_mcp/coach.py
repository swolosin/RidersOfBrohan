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
         "Modules/Camp.lua", "Modules/Professions.lua", "Modules/ClassCoach.lua", "Modules/Party.lua")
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
    party = party_summary(snap)
    grp = []
    if party and party["size"] >= 2:
        members = [lua.table_from({k: v for k, v in m.items() if v is not None}) for m in party["members"]]
        grp = _texts(ns.Party.Advice(lua.table_from({"level": level, "size": party["size"], "raid": party["raid"],
                                                     "members": lua.table_from(members)})))
    return {"camping": camp, "professions": prof, "class": cls, "party": grp,
            "note": "Camping facts: Blizzard's camping article and warcrafttavern. Profession ranks are Classic "
                    "numbers, unconfirmed for Forever. No source mentions a campfire reputation. Class "
                    "milestones are Classic levels, unconfirmed for Forever. Party: quest items drop per player "
                    "(Icy Veins, 4 Oct 2026); dungeon kill XP is cancelled for the party when a member is more "
                    "than 12 levels above the mob (Blizzard, 14 Nov 2026; exact edge UNCONFIRMED)."}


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


# ---------------------------------------------------------------------------------- grouping
# In a party, a kill counts for every member's quest, but quest items drop for each player on their
# own (Icy Veins, 4 Oct 2026; Blizzard's hotfixes since launch only fix some named items, Nov 6-17
# 2026, news 24315281). So a group finishes kill quests at solo speed and collect quests slower.
# PARTY_KILL_BONUS is our own modest weight for that, not a measured number: enough to put a kill
# quest ahead of a collect quest worth up to about 20% more XP, never ahead of a much better one.
PARTY_KILL_BONUS = 1.2
PARTY_GAP = 10           # same as Party.GAP in the addon: warn when a member is this far from you


def _members(raw) -> list[dict]:
    if isinstance(raw, dict):  # an empty Lua table, or one the reader kept as a dict
        raw = [raw[k] for k in sorted(raw, key=lambda k: (not isinstance(k, int), k))]
    return [m for m in raw or [] if isinstance(m, dict)]


def party_summary(snap: dict) -> dict | None:
    """{size, raid, members: [{level, class}], level_gap} from the synced snapshot (/rob sync), None for
    a snapshot from before the addon recorded it. size counts the player; level_gap is the widest
    member-minus-player difference. No names: the addon never records them."""
    p = snap.get("party")
    if not isinstance(p, dict):
        return None
    members = [{"level": m.get("level"), "class": m.get("class")} for m in _members(p.get("members"))]
    level = snap.get("level") or 1
    gaps = [m["level"] - level for m in members if isinstance(m["level"], int)]
    gap = max(gaps, key=abs) if gaps else 0
    out = {"size": int(p.get("size") or 1), "raid": bool(p.get("raid")), "members": members, "level_gap": gap}
    if out["size"] >= 2:
        out["note"] = ("Grouped: kill objectives count for everyone, quest items drop per player, so prefer kill "
                       "quests." + (f" A member is {abs(gap)} levels {'above' if gap > 0 else 'below'} the player: in "
                                    "dungeons a mob gives the party no XP when anyone is more than 12 levels above it."
                                    if abs(gap) > PARTY_GAP else ""))
    return out


def party_size(snap: dict) -> int:
    p = party_summary(snap)
    return p["size"] if p else 1


def quest_score(q: dict, size: int = 1) -> float:
    """How the AI ranks a quest to offer: its XP, times PARTY_KILL_BONUS for a kill quest when the
    player is in a group of 2 or more (collect quests keep their XP: their drops are per player)."""
    xp = float(q.get("xp") or 0)
    return xp * PARTY_KILL_BONUS if size >= 2 and q.get("kind") == "kill" else xp
