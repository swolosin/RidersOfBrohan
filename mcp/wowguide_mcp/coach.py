"""The guide's camping, profession, class and training coaches, for the AI.

Loads the addon's own pure Lua (Data/Camping.lua, Data/Professions.lua, Data/ClassMilestones.lua,
Data/Upgrades.lua and the matching Modules/) next to the baked data, so the AI says exactly what
`/rob camp`, `/rob prof`, `/rob class` and `/rob train` say in game. Reads only the synced snapshot;
nothing here touches the game.
"""
from __future__ import annotations

import re

from . import db

COLOR = re.compile(r"\|c[0-9a-fA-F]{8}|\|r")

FILES = ("Data/Camping.lua", "Data/Professions.lua", "Data/ClassMilestones.lua", "Data/Upgrades.lua",
         "Modules/Camp.lua", "Modules/Professions.lua", "Modules/ClassCoach.lua", "Modules/Party.lua", "Modules/Trainer.lua")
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
    trn = _texts(ns.Trainer.Advice(_training_ctx(lua, ns, snap)))
    return {"camping": camp, "professions": prof, "class": cls, "party": grp, "training": trn,
            "note": "Training: costs come from the player's class trainer list as last seen in game (/rob train); "
                    "with no visit yet they are a rough Classic guess, UNCONFIRMED for Forever. Riding: Apprentice 100 g "
                    "at 40, Journeyman 1000 g plus a 200 g swift mount at 60 (Warcraft Tavern). Camping facts: Blizzard's camping article and warcrafttavern. Profession ranks are Classic "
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


# ---------------------------------------------------------------------------------- training
def _training_raw(snap: dict) -> dict:
    prof = snap.get("profile") if isinstance(snap.get("profile"), dict) else {}
    t = prof.get("training")
    return t if isinstance(t, dict) else {}


def _training_ctx(lua, ns, snap: dict):
    """Trainer.Advice's ctx, worked out by the addon's own Trainer.Budget from the synced trainer list."""
    t = _training_raw(snap)
    levels = [e for e in (t.get("levels") if isinstance(t.get("levels"), list) else []) if isinstance(e, dict)]
    cache = None
    # a visit (seenAt) counts even with an empty list: everything was bought (Trainer.Visited decides)
    if levels or t.get("seenAt") is not None:
        c = {"hidesUnavailable": bool(t.get("hidesUnavailable")), "levels": lua.table_from([
            lua.table_from({"level": int(e.get("level") or 0), "cost": int(e.get("cost") or 0), "count": int(e.get("count") or 0)})
            for e in levels])}
        for k in ("seenAt", "seenLevel"):
            if isinstance(t.get(k), (int, float)):
                c[k] = int(t[k])
        cache = lua.table_from(c)
    level = int(snap.get("level") or 1)
    ctx = {"level": level, "money": int(snap.get("money") or 0), "budget": ns.Trainer.Budget(cache, level)}
    riding = ns.Trainer.Riding(t.get("ridingRank"), snap.get("class"))
    if riding:
        ctx["riding"] = riding
    return lua.table_from(ctx)


def training_summary(snap: dict) -> dict | None:
    """Can the player afford training? {source, now, next, money, short_now, short_next, can_afford_now,
    riding, ...} from the synced snapshot (copper plus "1g 20s" text). Costs come from the class trainer's
    list as last seen in game; with no visit they are a rough Classic estimate (estimate: true)."""
    if not snap.get("level"):
        return None
    lua, ns = _ns()
    ctx = _training_ctx(lua, ns, snap)
    b, money, fmt = ctx.budget, ctx.money, ns.Trainer.FormatMoney
    t = _training_raw(snap)
    nxt = [{"level": b.next[i].level, "cost": b.next[i].cost, "count": b.next[i].count, "gold": fmt(b.next[i].cost),
            "estimate": bool(b.next[i].estimate)} for i in range(1, len(b.next) + 1)]
    now = b.now.cost
    total = now + sum(n["cost"] for n in nxt)
    now_d = {"cost": now, "count": b.now.count, "gold": fmt(now), "estimate": bool(b.now.estimate)}
    if b.now.estimate:  # the part of now that is a guess, and for which levels
        now_d.update(estimate_cost=int(b.now.estCost or 0), estimate_levels=[int(b.now["from"]), int(b.now.to)])
    out = {"source": (f"class trainer list seen at level {t.get('seenLevel')}" if b.cached else
                      "estimate: no class trainer visit yet (rough Classic guess, UNCONFIRMED for Forever)"),
           "now": now_d,
           "next": nxt, "money": money, "money_gold": fmt(money), "can_afford_now": money >= now,
           "short_now": max(0, now - money), "short_next": max(0, total - money),
           "hides_unavailable": bool(t.get("hidesUnavailable")), "seen_at": t.get("seenAt")}
    r = ctx.riding
    if r:
        out["riding"] = {"level": r.lvl, "cost": r.cost, "honored": r.honored, "name": r.name, "gold": fmt(r.cost),
                         "after_training": max(0, money - total)}
        if r.unknown:  # the Riding skill couldn't be read (skill ID UNCONFIRMED for Forever): may already be learned
            out["riding"]["rank_unknown"] = True
    return out
