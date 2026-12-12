"""One-call lookups for AI agents: names that forgive typos, and compact answers.

Built on db.py's index of the baked RidersOfBrohan_Data (offline, the same data the arrow uses).
Every answer is small on purpose (ids, levels, places as zone + x, y map percent) and says which
tool to call next. Nothing here goes online or touches the game.
"""
from __future__ import annotations

import contextlib
import re
import unicodedata
from collections import Counter

from . import db, game

# ---------------------------------------------------------------------------------- dungeons
# Instance map id (quests' `im`) -> name and the zone the entrance is in. The ids are the client's
# instance map ids; each name was checked against the quests that carry it in our data (2026-12-12:
# 33 has "Deathstalkers in Shadowfang", 36 "Red Silk Bandanas"...). The entrance zone is Classic
# knowledge, UNCONFIRMED for Forever; no entrance coordinates: our data has none, so we give none.
# Forever-only instances (2832, 2856, 2875, 2959, 2998, 2999, 3065) have no confirmed name and stay out.
DUNGEONS = {
    389: ("Ragefire Chasm", "Orgrimmar"), 36: ("The Deadmines", "Westfall"), 43: ("Wailing Caverns", "The Barrens"),
    33: ("Shadowfang Keep", "Silverpine Forest"), 34: ("The Stockade", "Stormwind City"),
    48: ("Blackfathom Deeps", "Ashenvale"), 90: ("Gnomeregan", "Dun Morogh"), 47: ("Razorfen Kraul", "The Barrens"),
    189: ("Scarlet Monastery", "Tirisfal Glades"), 129: ("Razorfen Downs", "The Barrens"), 70: ("Uldaman", "Badlands"),
    209: ("Zul'Farrak", "Tanaris"), 349: ("Maraudon", "Desolace"), 109: ("Sunken Temple", "Swamp of Sorrows"),
    230: ("Blackrock Depths", "Searing Gorge"), 229: ("Blackrock Spire", "Searing Gorge"), 429: ("Dire Maul", "Feralas"),
    289: ("Scholomance", "Western Plaguelands"), 329: ("Stratholme", "Eastern Plaguelands"),
    249: ("Onyxia's Lair", "Dustwallow Marsh"), 409: ("Molten Core", "Searing Gorge"), 469: ("Blackwing Lair", "Searing Gorge"),
    309: ("Zul'Gurub", "Stranglethorn Vale"), 509: ("Ruins of Ahn'Qiraj", "Silithus"), 531: ("Temple of Ahn'Qiraj", "Silithus"),
    533: ("Naxxramas", "Eastern Plaguelands"),
}
DUNGEON_ALIASES = {"sfk": 33, "vc": 36, "wc": 43, "bfd": 48, "gnomer": 90, "rfk": 47, "sm": 189, "rfd": 129,
                   "ulda": 70, "zf": 209, "mara": 349, "brd": 230, "brs": 229, "ubrs": 229, "lbrs": 229,
                   "scholo": 289, "strat": 329, "rfc": 389, "mc": 409, "bwl": 469, "zg": 309, "aq20": 509, "aq40": 531,
                   "naxx": 533, "stocks": 34, "ony": 249, "dim": 429, "dme": 429, "dmw": 429, "dmn": 429}
# Short names players use for two different places: both come back, flagged ambiguous, no "best".
# (kind, id): "dm" is The Deadmines or Dire Maul; "st" is Sunken Temple or Stranglethorn Vale (zone 1434).
ALIAS_AMBIGUOUS = {"dm": (("dungeon", 36), ("dungeon", 429)), "st": (("dungeon", 109), ("zone", 1434))}

# ---------------------------------------------------------------------------------- words
# Words that say what the player wants, not which thing: optional when matching names.
STOP = {"the", "a", "an", "of", "in", "at", "to", "for", "where", "wheres", "is", "are", "do", "does", "did", "i", "im", "get",
        "find", "who", "whos", "what", "whats", "drops", "drop", "dropped", "level", "lvl", "how", "can", "my", "me", "nearest",
        "closest", "near", "nearby", "quest", "quests", "npc", "mob", "mobs", "item", "items", "recipe", "zone", "dungeon",
        "instance", "which", "from", "on", "stuck", "with", "and", "buy", "sell", "go", "there", "it", "this", "that", "about",
        "show", "tell", "give", "gives", "start", "starts", "turnin", "spawn", "spawns", "kill", "killed",
        "best", "good", "worth", "or", "any", "some", "you", "please", "located", "location", "horde",
        "alliance", "boss", "pattern", "plans", "formula", "schematic"}
KIND_WORDS = {"quest": "quest", "quests": "quest", "npc": "npc", "mob": "npc", "mobs": "npc", "boss": "npc", "item": "item",
              "items": "item", "drop": "item", "drops": "item", "recipe": "recipe", "pattern": "recipe", "plans": "recipe",
              "formula": "recipe", "schematic": "recipe", "zone": "zone", "dungeon": "dungeon", "instance": "dungeon"}
FACTION_WORDS = {"horde": "H", "alliance": "A", "orc": "H", "undead": "H", "tauren": "H", "troll": "H", "human": "A",
                 "dwarf": "A", "gnome": "A", "elf": "A", "nelf": "A"}
# service words -> the DB.FindService query (it matches services, title, trainer specialty and name)
SERVICES = {"innkeeper": "innkeeper", "inn": "innkeeper", "hearth": "innkeeper", "flight": "flight master", "fp": "flight master",
            "flightmaster": "flight master", "gryphon": "flight master", "wyvern": "flight master", "windrider": "flight master",
            "hippogryph": "flight master", "bat": "flight master", "repair": "repair", "repairs": "repair", "bank": "banker",
            "banker": "banker", "auction": "auctioneer", "auctioneer": "auctioneer", "ah": "auctioneer", "stable": "stable master",
            "trainer": "trainer", "vendor": "vendor", "battlemaster": "battlemaster", "spirit": "spirit healer"}
SERVICE_FILLER = {"master", "house", "point", "keeper", "path", "handler", "rider", "wind", "healer"}


def norm(s) -> str:
    """lowercase, accents and apostrophes gone ("Mor'Ladim" -> "morladim"), punctuation -> spaces."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"['`’]", "", s)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def edit_distance(a: str, b: str, cap: int = 3) -> int:
    """Levenshtein with adjacent swaps ("teh" -> "the" is 1); stops counting past cap."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev2, prev = None, list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            if prev2 is not None and i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        if min(cur) > cap:
            return cap + 1
        prev2, prev = prev, cur
    return prev[-1]


def token_sim(q: str, v: str) -> float:
    """How well a query word stands for a word of a name: 1 same, ~0.9 partial word or plural, ~0.8 one typo."""
    if q == v:
        return 1.0
    if len(q) >= 3 and v.startswith(q):
        return 0.85 + 0.1 * len(q) / len(v)              # "gnarl" -> "gnarlpine"
    if len(v) >= 4 and q.startswith(v) and len(q) - len(v) <= 2:
        return 0.9                                       # "hoggers" -> "hogger"
    if len(q) < 4:
        return 0.0
    allowed = 1 if len(q) <= 5 else 2
    d = edit_distance(q, v, allowed)
    if d > allowed:
        return 0.0
    return 0.82 - 0.08 * (d - 1)


# ---------------------------------------------------------------------------------- the index
_cache: dict = {}


def _built() -> dict:
    """Rows of db._index() plus dungeons, with a word index; rebuilt after a re-bake."""
    rows = db._index()
    if _cache.get("rows_src") is rows:
        return _cache
    _, ns = db._ns()
    full = list(rows)
    dq: dict[int, list[int]] = {}
    for qid, q in ns["quests"].items():
        if q.im and int(q.im) in DUNGEONS:
            dq.setdefault(int(q.im), []).append(int(qid))
    for mid, (name, zone) in DUNGEONS.items():
        full.append((name.lower(), "dungeon", mid, {"name": name, "zone": zone, "quests": len(dq.get(mid, []))}))
    toks, by_word, compact = [], {}, []
    for i, (name, *_rest) in enumerate(full):
        t = norm(name).split()
        toks.append(t)
        compact.append("".join(t))
        for w in set(t):
            by_word.setdefault(w, []).append(i)
    _cache.clear()
    _cache.update(rows_src=rows, rows=full, toks=toks, by_word=by_word, compact=compact, dungeon_quests=dq,
                  vocab=sorted(by_word))
    return _cache


def _word_matches(q: str, idx: dict) -> dict[str, float]:
    """Every indexed word that this query word can stand for, with how well."""
    key = ("wm", q)
    if key in idx:
        return idx[key]
    got = {}
    for v in idx["vocab"]:
        s = token_sim(q, v)
        if s:
            got[v] = s
    idx[key] = got
    return got


def parse(query: str) -> dict:
    """Split a question into name words and hints: kinds, faction, service, dungeon alias."""
    words = norm(query).split()
    kinds = {KIND_WORDS[w] for w in words if w in KIND_WORDS}
    faction = next((FACTION_WORDS[w] for w in words if w in ("horde", "alliance")), None)
    service = [SERVICES[w] for w in words if w in SERVICES]
    name = [w for w in words if w not in STOP]
    return {"words": words, "name": name or words, "kinds": kinds, "faction": faction, "service": service}


def match(query: str, kind: str | None = None, w: dict | None = None, limit: int = 5, zone_id: int | None = None) -> list[dict]:
    """Rows whose name fits the query, best first: [{score, kind, id, name, facts}]. Typos, partial
    words, any order, apostrophes and case don't matter. w (a character) puts quests in their log
    and of their faction first."""
    idx = _built()
    p = parse(query)
    req = p["name"]
    opt = [x for x in p["words"] if x not in req]
    if not req:
        return []
    per_word = [_word_matches(x, idx) for x in req]
    cand: Counter = Counter()
    for wm in per_word:
        rows = set()
        for v in wm:
            rows.update(idx["by_word"][v])
        for r in rows:
            cand[r] += 1
    need = len(req)
    full = [r for r, n in cand.items() if n == need]
    partial = not full
    if partial:     # nothing has every word: take what has most of them (at least half)
        best_n = max(cand.values(), default=0)
        full = [r for r, n in cand.items() if n == best_n and best_n * 2 >= need]
    qcompact = "".join(req)
    whole = set()
    if len(qcompact) >= 5:   # "thunderbluff" -> "Thunder Bluff"
        have = set(full)
        whole = {i for i, c in enumerate(idx["compact"]) if c.startswith(qcompact) and i not in have}
        full += list(whole)
    amb_alias = qcompact in ALIAS_AMBIGUOUS
    targets = ALIAS_AMBIGUOUS.get(qcompact) or ((("dungeon", DUNGEON_ALIASES[qcompact]),) if qcompact in DUNGEON_ALIASES else ())
    in_log = set((w or {}).get("in_log") or [])
    fac = (w or {}).get("faction")
    out = []
    for r in set(full):
        name, k, ident, facts = idx["rows"][r]
        if kind and k != kind:
            continue
        toks = idx["toks"][r]
        sims = [max((wm.get(t, 0.0) for t in toks), default=0.0) for wm in per_word]
        got = [s for s in sims if s]
        score = 100.0 * sum(got) / need
        comp = idx["compact"][r]
        if comp == qcompact:
            score = max(score, 98.0)
        elif comp.startswith(qcompact) and len(qcompact) >= 5:
            score = max(score, 86.0)
        if " ".join(toks) == " ".join(req):
            score += 20
        score += 2 * sum(1 for x in opt if x in toks)
        score -= min(10, 2 * max(0, len(toks) - len(got)))      # "Linen Cloth" before "Bolt of Linen Cloth"
        if k in p["kinds"]:
            score += 8
        if k == "quest":
            if ident in in_log:
                score += 15
            qf = facts.get("faction")
            if fac and qf and qf != fac:
                score -= 8
        loc = facts.get("at") or facts.get("giver_at")
        if zone_id and isinstance(loc, dict) and loc.get("mapID") == zone_id:
            score += 6
        is_alias = (k, ident) in targets
        if is_alias:
            score += 30
        out.append({"score": round(score, 1), "kind": k, "id": ident, "name": facts.get("name") or name, "facts": facts,
                    "partial": (partial and r not in whole) or None, "alias_ambiguous": (is_alias and amb_alias) or None})
    for tk, tid in targets:
        if kind not in (None, tk) or any(o["kind"] == tk and o["id"] == tid for o in out):
            continue
        if tk == "dungeon":
            n, z = DUNGEONS[tid]
            facts = {"name": n, "zone": z}
        else:
            n = db.zone_name(tid) or str(tid)
            facts = {"name": n}
        out.append({"score": 100.0, "kind": tk, "id": tid, "name": n, "facts": facts, "alias_ambiguous": amb_alias or None})
    order = {"zone": 0, "dungeon": 1, "npc": 2, "quest": 3, "item": 4, "recipe": 5}
    out.sort(key=lambda o: (-o["score"], order.get(o["kind"], 9), len(o["name"]), str(o["id"])))
    return out[:limit]


def zone_in_query(query: str) -> tuple[int | None, str]:
    """A zone named in the query ("flight master ashenvale") and the query without it."""
    _, ns = db._ns()
    words = norm(query).split()
    best = None
    for mid, name in (ns.zones or {}).items():
        zt = norm(name).split()
        core = [t for t in zt if t not in ("the", "city")] or zt
        n = len(core)
        for i in range(len(words) - n + 1):
            if words[i:i + n] == core and (best is None or n > best[2]):
                best = (int(mid), i, n)
        if "".join(core) in words and (best is None or n > best[2]):      # "thunderbluff"
            best = (int(mid), words.index("".join(core)), 1)
    if not best:
        return None, query
    mid, i, n = best
    return mid, " ".join(words[:i] + words[i + n:])


def resolve_zone(name: str) -> int | None:
    """Zone id for a name with typos ("westfal", "stv" is not handled: use the name)."""
    got = db.zone_id(name) if name else None
    if got:
        return got
    hits = match(name, "zone", limit=1)
    return hits[0]["id"] if hits and hits[0]["score"] >= 70 else None


# ---------------------------------------------------------------------------------- compact facts
def at(loc) -> dict | None:
    """{zone, x, y} from a db location dict or a Lua {map, x, y} triple."""
    if loc is None:
        return None
    if isinstance(loc, dict):
        return {"zone": loc.get("zone"), "x": loc.get("x"), "y": loc.get("y")} if loc.get("zone") else None
    c = db._py(loc)
    if not c or len(c) < 3:
        return None
    z = db.zone_name(c[0])
    return {"zone": z, "x": c[1], "y": c[2]} if z else None


def _npc_name(i) -> str | None:
    _, ns = db._ns()
    n = ns.npcs[i] if i else None
    if n is not None:
        return n.n
    s = ns.services[i] if i and ns.services is not None else None
    return s.n if s is not None else None


def _reverse() -> dict:
    """Quests each NPC gives / takes, items each NPC drops, items each recipe makes. Built once per bake."""
    idx = _built()
    if "rev" in idx:
        return idx["rev"]
    _, ns = db._ns()
    gives, ends, drops, made_by = {}, {}, {}, {}
    for qid, q in ns["quests"].items():
        if q.s:
            gives.setdefault(int(q.s), []).append(int(qid))
        if q.e:
            ends.setdefault(int(q.e), []).append(int(qid))
    shared = Counter()   # (map, x, y) of objects named like the item they hold -> how many items list it
    for iid, it in ns["items"].items():
        for d in db._py(it.d) or []:
            drops.setdefault(int(d[0]), []).append((int(iid), d[1] if len(d) > 1 else None))
        for o in db._py(it.o) or []:
            if isinstance(o, dict) and o.get("n") == it.n:
                shared[(o.get("m"), o.get("x"), o.get("y"))] += 1
    for prof, recipes in ns["recipes"].items():
        for rid, r in recipes.items():
            if r.cr:
                made_by.setdefault(int(r.cr), []).append((str(prof), int(rid)))
    idx["rev"] = {"gives": gives, "ends": ends, "drops": drops, "made_by": made_by, "shared_objects": shared}
    return idx["rev"]


def _quest_row(qid: int) -> dict:
    _, ns = db._ns()
    q = ns.quests[qid]
    return {k: v for k, v in {"id": qid, "name": q.n, "level": q.l, "xp": q.xp, "faction": q.f}.items() if v is not None}


def _fits_faction(q, faction: str | None) -> bool:
    return not faction or not q.f or q.f == faction


def _camps(npc_id: int, n: int = 3) -> list[dict]:
    _, ns = db._ns()
    got = ns.DB.Camps(npc_id)
    out = []
    for c in (db._py(got) or [])[:n]:
        z = db.zone_name(c[0])
        if z:
            out.append({"zone": z, "x": round(c[1], 1), "y": round(c[2], 1), "spawns": c[3] if len(c) > 3 else None})
    return out


def dropped_by(item_id: int, n: int = 4) -> list[dict]:
    """Mobs that drop an item, best chance first, with level and their main camp."""
    _, ns = db._ns()
    it = ns["items"][item_id]
    rows = []
    for d in (db._py(it.d) if it is not None else None) or []:
        npc = int(d[0])
        ch = d[1] if len(d) > 1 else None
        rows.append((-(ch or 0), npc, ch))
    rows.sort()
    out = []
    for _, npc, ch in rows[:n]:
        camp = _camps(npc, 1)
        out.append({k: v for k, v in {"npc": npc, "name": _npc_name(npc), "level": db._mob_level(npc),
                                      "chance_pct": round(ch * 100, 1) if isinstance(ch, (int, float)) else None,
                                      "at": camp[0] if camp else at(ns.npcs[npc].c if ns.npcs[npc] is not None else None)}.items()
                    if v is not None})
    return out


def _objects(item_id: int, n: int = 3) -> list[dict]:
    """Objects or nodes that hold the item. A spot named like the item that 3+ unrelated items also list
    is a bake artefact (one container's spots copied to every item it can hold): left out."""
    _, ns = db._ns()
    it = ns["items"][item_id]
    shared = _reverse()["shared_objects"]
    obj = [o for o in db._py(it.o) or [] if isinstance(o, dict)
           and not (o.get("n") == it.n and shared.get((o.get("m"), o.get("x"), o.get("y")), 0) >= 3)] if it is not None else []
    out = []
    for o in obj[:n]:
        z = db.zone_name(o.get("m"))
        if z:
            out.append({"what": o.get("n"), "zone": z, "x": o.get("x"), "y": o.get("y")})
    return out


def quest_brief(qid: int, w: dict | None = None, log: dict | None = None) -> dict | None:
    """A quest in a few lines: who, where, what, XP, chain; with a character also the best spot for
    their level and their progress when it's in their log."""
    s = db.quest_summary(qid, w)
    if s is None:
        return None
    goal = [f"kill {k['count']} {k['name']}" + (f" (level {k['mob_level']})" if k.get("mob_level") else "") for k in s["kill"]]
    items = []
    for it in s["items"]:
        items.append({"item": it["item"], "name": it["name"], "count": it["count"], "dropped_by": dropped_by(it["item"], 2)})
    out = {"id": qid, "name": s["name"], "level": s["level"], "min_level": s["min_level"], "xp": s["xp"], "kind": s["kind"],
           "giver": s["giver"], "giver_at": at(s["start"]), "turn_in_to": s["turn_in_to"], "turn_in_at": at(s["end"]),
           "goal": s["goal"], "kill": goal or None, "collect": items or None, "starts_from_item": s["starts_from_item"],
           "previous": s["previous"], "next": s["next"]}
    if w:
        bs = s.get("best_spot")
        out["best_spot"] = {k: bs[k] for k in ("zone", "x", "y", "what", "mob_level", "fit") if bs.get(k) is not None} if bs else None
        if s.get("next_part_returns_here"):
            out["next_part_returns_here"] = s["next_part_returns_here"]
        if s.get("wrong_spot_reports"):
            out["player_marked_wrong"] = len(s["wrong_spot_reports"])
    if log is not None:
        out["in_log"] = True
        out["complete"] = bool(log.get("complete"))
        left = [o.get("text") for o in log.get("objectives") or [] if isinstance(o, dict) and not o.get("done")]
        if left:
            out["left"] = left
    return {k: v for k, v in out.items() if v not in (None, [], {})}


def npc_brief(npc_id: int, w: dict | None = None) -> dict | None:
    _, ns = db._ns()
    n = ns.npcs[npc_id]
    s = ns.services[npc_id] if ns.services is not None else None
    if n is None and s is None:
        return None
    rev = _reverse()
    fac = (w or {}).get("faction")
    # quests of the player's faction; when that leaves none, all of them (each row says its faction)
    gives = [_quest_row(q) for q in rev["gives"].get(npc_id, []) if _fits_faction(ns.quests[q], fac)] or \
        [_quest_row(q) for q in rev["gives"].get(npc_id, [])]
    ends = [_quest_row(q) for q in rev["ends"].get(npc_id, []) if _fits_faction(ns.quests[q], fac)] or \
        [_quest_row(q) for q in rev["ends"].get(npc_id, [])]
    drops = sorted(rev["drops"].get(npc_id, []), key=lambda d: -(d[1] or 0))[:6]
    out = {"id": npc_id, "name": (n.n if n is not None else s.n), "level": db._mob_level(npc_id),
           "title": s.t if s is not None else None, "services": db._py(s.sv) if s is not None else None,
           "trains": s.tr if s is not None else None, "faction": db._py(s.f) if s is not None else None,
           "at": at(n.c if n is not None and n.c else (s.c if s is not None else None)),
           "camps": _camps(npc_id) if n is not None and n.sp else None,
           "gives_quests": sorted(gives, key=lambda r: r.get("level") or 0)[:8] or None,
           "takes_quests": sorted(ends, key=lambda r: r.get("level") or 0)[:8] or None,
           "drops_quest_items": [{"item": i, "name": ns.DB.ItemName(i), "chance_pct": round(c * 100, 1) if c else None}
                                 for i, c in drops] or None}
    if len(gives) > 8:
        out["gives_quests_total"] = len(gives)
    return {k: v for k, v in out.items() if v not in (None, [], {})}


def gather_zones(item_name: str, n: int = 3) -> dict | None:
    """Herb or ore nodes that give the item, by zone (most nodes first): herbs share the item's name,
    ores come from "<metal> Vein" / "<metal> Deposit"."""
    _, ns = db._ns()
    if ns.nodes is None:
        return None
    name = str(item_name)
    metal = name[:-4].lower() if name.endswith(" Ore") else None
    for kind in ("herb", "mine"):
        per = Counter()
        for mid, nodes in (ns.nodes[kind] or {}).items():
            for nd in nodes.values():
                nn = str(nd[1])
                if nn == name or (metal and kind == "mine" and metal in nn.lower() and ("vein" in nn.lower() or "deposit" in nn.lower())):
                    per[int(mid)] += 1
        if per:
            return {"profession": "Herbalism" if kind == "herb" else "Mining",
                    "zones": [{"zone": db.zone_name(m), "nodes": c} for m, c in per.most_common(n) if db.zone_name(m)],
                    "next": "gathering_spots(zone, profession) for the densest spots at their skill"}
    return None


def item_brief(item_id: int, w: dict | None = None) -> dict | None:
    lua, ns = db._ns()
    name = ns.DB.ItemName(item_id)
    if not name:
        return None
    uses = ns.DB.ItemUses(item_id)
    quests = [int(q) for q in db._py(uses.quests) or []]
    fac = (w or {}).get("faction")
    quests = [q for q in quests if ns.quests[q] is not None and _fits_faction(ns.quests[q], fac)]
    recipes = [{"profession": str(r.prof), "recipe": r.rec.n, "skill": (db._py(r.rec.s) or [None])[0], "count": r.count}
               for r in (uses.recipes[i] for i in range(1, len(uses.recipes) + 1))]
    made = [{"profession": p, "recipe": ns.recipes[p][rid].n, "skill": (db._py(ns.recipes[p][rid].s) or [None])[0]}
            for p, rid in _reverse()["made_by"].get(item_id, [])][:3]
    out = {"id": item_id, "name": name, "gather": gather_zones(name), "dropped_by": dropped_by(item_id) or None,
           "objects": _objects(item_id) or None,
           "made_by": made or None, "quests_need_it": [_quest_row(q) for q in quests[:6]] or None,
           "recipes_use_it": len(recipes) or None, "recipes": recipes[:4] or None}
    if w and w.get("faction"):
        try:
            kr = db.keep_reason(item_id, w)
        except Exception:  # noqa: BLE001 - no character data: no advice
            kr = None
        out["keep"] = kr[1] if kr else None
        out["sell_advice"] = ("keep: " + kr[1]) if kr else ("no quest or profession of yours needs it: sell or post it"
                                                           if not quests else "a quest you could take needs it")
    price = _price(item_id)
    if price:
        out["auction_price"] = price
    if not out.get("dropped_by") and not out.get("objects") and not made and not out.get("gather"):
        out["where_else"] = "our data has no drop or node for it: item_sources (EverlookDB) lists vendors and every dropper"
    return {k: v for k, v in out.items() if v not in (None, [], {})}


def _price(item_id: int) -> str | None:
    try:
        items, _ = game.tsm_prices()
    except Exception:  # noqa: BLE001 - no TSM: no price
        return None
    rec = items.get(str(item_id)) or items.get(f"i:{item_id}")
    return game.money(rec.get("marketValue")) if rec and rec.get("marketValue") else None


def recipe_brief(recipe_id: int) -> dict | None:
    lua, ns = db._ns()
    for prof, recipes in ns["recipes"].items():
        r = recipes[recipe_id]
        if r is not None:
            return {k: v for k, v in {"id": recipe_id, "name": r.n, "profession": str(prof), "skill_colors": db._py(r.s),
                    "reagents": [{"item": re[0], "name": ns.DB.ItemName(re[0]), "count": re[1]} for re in db._py(r.re) or []],
                    "learn": ns.DB.RecipeSource(r), "creates_item": r.cr}.items() if v not in (None, [], {})}
    return None


def dungeon_brief(map_id: int, faction: str | None = None) -> dict:
    _, ns = db._ns()
    name, zone = DUNGEONS[map_id]
    qs = [q for q in _built()["dungeon_quests"].get(map_id, []) if _fits_faction(ns.quests[q], faction)]
    lv = sorted(ns.quests[q].l for q in qs if ns.quests[q].l)
    rows = sorted((_quest_row(q) | {"giver_at": at(ns.quests[q].sl)} for q in qs), key=lambda r: r.get("level") or 0)
    return {"id": map_id, "name": name, "entrance_zone": zone, "entrance_zone_source": "Classic, UNCONFIRMED for Forever",
            "quests": len(qs), "quest_levels": f"{lv[0]}-{lv[-1]}" if lv else None, "quest_list": [r for r in rows if r.get("giver_at")][:8],
            "entrance": "not in our data: read the zone's Wowhead Forever page or search the web for "
                        f"'WoW Forever {name} entrance'; never guess coordinates"}


def services_in(query: str, map_id: int | None, faction: str | None, x=None, y=None, n: int = 3) -> list[dict]:
    """db.find_service limited to one zone (nearest first when x, y are known), both factions when faction is None."""
    out = []
    for f in ([faction] if faction else ["A", "H"]):
        for h in db.find_service(query, f, db.zone_name(map_id) if map_id else None, x, y, limit=200):
            if map_id and (h["at"] or {}).get("mapID") != map_id:
                continue
            row = {k: v for k, v in {"npc": h["npc"], "name": h["name"], "title": h["title"], "trains": h["trains"],
                   "at": at(h["at"]), "faction": None if faction else {"A": "Alliance", "H": "Horde"}[f],
                   "distance_map_pct": h["distance_map_pct"]}.items() if v is not None}
            if all(r["npc"] != row["npc"] for r in out):
                out.append(row)
    out.sort(key=lambda r: r.get("distance_map_pct", 999))
    return out[:n]


def zone_brief(map_id: int, level: int | None = None, faction: str | None = None, w: dict | None = None, limit: int = 10) -> dict:
    """What a zone holds for a level and faction: quest levels, the best quests to take (by XP), flight
    masters and innkeepers."""
    lua, ns = db._ns()
    done = set((w or {}).get("completed") or []) | set((w or {}).get("in_log") or [])
    who_t = db._who_t(lua, w) if w and w.get("class") else None
    lv, rows = [], []
    for qid, q in ns["quests"].items():
        sl = q.sl
        if sl is None or sl[1] != map_id or q.rep or not _fits_faction(q, faction):
            continue
        if who_t is not None and ns.DB.Eligible(q, who_t) is not True:
            continue
        if q.l:
            lv.append(int(q.l))
        if int(qid) in done or q.im:
            continue
        if level is not None and not (q.l and level - 3 <= q.l <= level + 3 and (q.min or 0) <= level):
            continue
        rows.append((-(q.xp or 0), int(qid)))
    rows.sort()
    best = [_quest_row(qid) | {"kind": ns.DB.QuestKind(ns.quests[qid]), "giver_at": at(ns.quests[qid].sl)} for _, qid in rows[:limit]]
    lv.sort()
    out = {"id": map_id, "zone": db.zone_name(map_id), "faction": {"A": "Alliance", "H": "Horde"}.get(faction or ""),
           "quest_levels": f"{lv[len(lv) // 10]}-{lv[(len(lv) * 9) // 10]}" if lv else None, "quests_here": len(lv),
           ("quests_for_level_" + str(level)) if level is not None else "top_quests": best,
           "more": max(0, len(rows) - limit) or None,
           "flight_masters": services_in("flight master", map_id, faction, n=4) or None,
           "innkeepers": services_in("innkeeper", map_id, faction, n=3) or None,
           "dungeons_here": [n for _, (n, z) in sorted(DUNGEONS.items()) if z == db.zone_name(map_id)] or None}
    return {k: v for k, v in out.items() if v not in (None, [], {})}


NEXT = {"quest": "quest_details([id]) for every field, quest_spots(id) for every camp",
        "npc": "npc_info([id]) for every spawn and drop (online)", "item": "item_info([id]) or item_sources([id]) (online, vendors)",
        "recipe": "profession_plan(profession) for what to craft next", "zone": "zone_info(zone, level=...)",
        "dungeon": "source_links / web search for the entrance", "service": "find_npc_service for more"}


def brief(kind: str, ident, w: dict | None, log: dict | None = None):
    if kind == "quest":
        return quest_brief(int(ident), w, log)
    if kind == "npc":
        return npc_brief(int(ident), w)
    if kind == "item":
        return item_brief(int(ident), w)
    if kind == "recipe":
        return recipe_brief(int(ident))
    if kind == "zone":
        return zone_brief(int(ident), (w or {}).get("level"), (w or {}).get("faction"), w, 6)
    if kind == "dungeon":
        return dungeon_brief(int(ident), (w or {}).get("faction"))
    return None


def _hit_row(h: dict) -> dict:
    f = h["facts"]
    row = {"kind": h["kind"], "id": h["id"], "name": h["name"]}
    for k in ("level", "title", "profession", "zone"):
        if f.get(k) is not None:
            row[k] = f[k]
    if f.get("faction"):
        row["faction"] = f["faction"]
    loc = at(f.get("at") or f.get("giver_at"))
    if loc:
        row["at"] = loc
    if f.get("dungeon"):
        row["dungeon"] = True
    return row


def _continent(map_id) -> int | None:
    """1 Kalimdor, 2 Eastern Kingdoms (DB.CONTINENT, Classic maps); None when unknown."""
    if map_id is None:
        return None
    _, ns = db._ns()
    c = ns.DB.CONTINENT[int(map_id)]
    return int(c) if c else None


def _service_rows(sq: str, zid, faction, w, limit: int) -> dict:
    """{services, note?} for a service query: in the zone asked about (or the player's), nearest first when we
    know where the player stands; else elsewhere, the player's continent first (never claimed as nearest)."""
    here = w if w and zid in (None, w.get("mapID")) else None
    mid = zid if zid is not None else (w or {}).get("mapID")
    if mid is None:
        rows = services_in(sq, None, faction, n=limit)
        return {"services": rows, "note": "not ordered by distance: no zone or synced position to measure from"} if rows else {}
    rows = services_in(sq, mid, faction, (here or {}).get("x"), (here or {}).get("y"), n=limit)
    if rows:
        return {"services": rows}
    rows = services_in(sq, None, faction, n=500)
    if not rows:
        return {}
    mine = (w or {}).get("mapID")
    cont = _continent(mine) if mine is not None else None
    whose = "your continent"
    if cont is None:
        cont, whose = _continent(mid), f"{db.zone_name(mid)}'s continent"
    if cont is not None:
        rows.sort(key=lambda r: _continent(db.zone_id((r.get("at") or {}).get("zone") or "")) != cont)   # stable
        note = f"no {sq} in {db.zone_name(mid)} in our data; these are elsewhere, {whose} first (not ordered by distance)"
    else:
        note = f"no {sq} in {db.zone_name(mid)} in our data; these are elsewhere, not ordered by distance"
    return {"services": rows[:limit], "note": note}


def lookup(query: str, kind: str | None = None, zone: str | None = None, faction: str | None = None, limit: int = 5,
           w: dict | None = None, log_by_id: dict | None = None) -> dict:
    """The lookup tool's answer: typed hits and, when one hit clearly wins, its facts (`best`)."""
    p = parse(query)
    faction = {"alliance": "A", "horde": "H"}.get((faction or "").lower(), faction) or p["faction"] or (w or {}).get("faction")
    zid = resolve_zone(zone) if zone else None
    rest = query
    if zid is None:
        zid, rest = zone_in_query(query)
        if zid is not None and not norm(rest).split():
            rest = query           # the query is just a zone name
    out: dict = {"query": query}
    # services: "nearest innkeeper", "horde flight master ashenvale", "herbalism trainer". A name that only shares a
    # service word ("Kraul Bat", "Darrowshire Spirit", "Innkeeper Farley") is matched first and wins when it fits well.
    svc = p["service"]
    name_q = rest if zid is not None and rest != query else query
    hits = None
    if svc and kind in (None, "npc", "service"):
        sq = svc[0]
        extra = [x for x in norm(rest).split() if x not in STOP and x not in SERVICES and x not in SERVICE_FILLER
                 and x not in FACTION_WORDS]
        if sq == "trainer" and extra:
            sq = extra[0] + " trainer"
        # essentially a service request: every other word is a service, zone or faction word, or a trainer's specialty
        service_request = not extra or (svc[0] == "trainer" and len(extra) == 1)
        if not service_request and kind != "service":
            hits = match(name_q, kind, w, max(limit, 6), zid)
        if service_request or not hits or hits[0]["score"] < 70:
            got = _service_rows(sq, zid, faction, w, limit)
            if got:
                out.update(got)
                out["service"] = sq
                out["next"] = "go to services[0].at; find_npc_service for more"
                if hits:   # weak name matches too, in case a name was meant
                    out["name_hits"] = [_hit_row(h) for h in hits[:3]]
                return out
    if hits is None:
        hits = match(name_q, kind, w, max(limit, 6), zid)
    if not hits and rest != query:
        hits = match(query, kind, w, max(limit, 6), zid)
    if not hits:
        out["hits"] = []
        out["note"] = ("Nothing by that name in our offline Forever data, even allowing typos. Try other words, "
                       "everlook_search (spells, enchants, items no quest uses), or a web search with 'WoW Forever'.")
        return out
    top = hits[0]
    second = hits[1] if len(hits) > 1 else None
    same_name = [h for h in hits if norm(h["name"]) == norm(top["name"]) and h["kind"] == top["kind"]]
    log = (log_by_id or {}).get(top["id"]) if top["kind"] == "quest" else None
    twins = len(same_name) > 1 and log is None          # same name, same kind: chain parts, faction copies
    alias_amb = bool(top.get("alias_ambiguous"))
    ambiguous = twins or alias_amb or (second is not None and top["score"] - second["score"] < 2)
    out["hits"] = [_hit_row(h) for h in hits[:limit]]
    if top.get("partial"):
        out["note"] = "no name has every word; these have most of them"
    if alias_amb:
        both = [h["name"] for h in hits if h.get("alias_ambiguous")]
        out["note"] = f"'{norm(query)}' is short for more than one place: {' or '.join(both)}. Ask which, or use the full name."
    elif not twins and top["score"] >= 70:
        out["best"] = brief(top["kind"], top["id"], w, log)
        out["next"] = NEXT.get(top["kind"])
    elif twins and top["kind"] == "quest" and top["score"] >= 70:   # chain parts / faction copies: a short brief each
        out["each"] = [brief("quest", h["id"], w) for h in same_name[:3]]
    if ambiguous:
        out["ambiguous"] = True
        out["next"] = ("several things fit: best is the first hit; to pick another, use its id with quest_details / item_info / "
                       "npc_info, or call lookup again with kind=...")
    return out


def resolve_quests(names: list[str], w: dict | None, log_by_id: dict | None = None) -> dict[str, list[int] | None]:
    """Quest names -> ids. Same-name quests: the one in the player's log, else every copy for their
    faction (chain parts share names), at most 3."""
    out = {}
    fac = (w or {}).get("faction")
    _, ns = db._ns()
    for name in names:
        hits = [h for h in match(name, "quest", w, 8) if h["score"] >= 70]
        if not hits:
            out[name] = None
            continue
        top = norm(hits[0]["name"])
        same = [h["id"] for h in hits if norm(h["name"]) == top]
        mine = [i for i in same if i in (log_by_id or {})]
        if fac:
            same = [i for i in same if _fits_faction(ns.quests[i], fac)] or same
        out[name] = mine[:1] or same[:3]
    return out


# ---------------------------------------------------------------------------------- one call to start
def log_by_id(snap: dict) -> dict[int, dict]:
    return {int(q["id"]): q for q in snap.get("quests") or [] if isinstance(q, dict) and q.get("id")}


def context(char: dict, w: dict, limit: int = 6) -> dict:
    """Everything an agent needs to start answering, small: who and where, plan status, the quest log
    with where to go for each, quests to pick up nearby, the nearest inn / flight master / repair,
    the best zones, and what needs attention."""
    snap = char.get("snapshot") or {}
    level = snap.get("level") or 1
    zone = db.zone_name(snap.get("mapID")) or snap.get("zone")
    xpmax = snap.get("xpMax") or 0
    me = {"name": char.get("character"), "level": level, "class": snap.get("class"), "race": snap.get("race"),
          "faction": snap.get("faction"), "zone": zone, "subzone": snap.get("subzone") or None, "x": snap.get("x"), "y": snap.get("y"),
          "xp_pct": round(100 * (snap.get("xp") or 0) / xpmax, 1) if xpmax else None,
          "rested_pct": round(100 * (snap.get("rested") or 0) / xpmax, 1) if xpmax else None,
          "money": game.money(snap.get("money")) if snap.get("money") is not None else None,
          "bags_free": snap.get("bagsFree"), "synced_minutes_ago": char.get("synced_minutes_ago")}
    out: dict = {"you": {k: v for k, v in me.items() if v not in (None, "")}}
    ps = snap.get("planStatus")
    if isinstance(ps, dict):
        out["plan"] = {k: ps.get(k) for k in ("status", "step", "total", "title") if ps.get(k) is not None}
    here = {"zone": zone, "x": snap.get("x"), "y": snap.get("y")}
    logs = []
    for qid, e in log_by_id(snap).items():
        s = db.quest_summary(qid, w)
        row = {"id": qid, "name": e.get("title") or (s or {}).get("name"), "level": e.get("level") or (s or {}).get("level"),
               "complete": bool(e.get("complete"))}
        left = [o.get("text") for o in e.get("objectives") or [] if isinstance(o, dict) and not o.get("done") and o.get("text")]
        if left and not row["complete"]:
            row["left"] = left
        if s:
            go = at(s["end"]) if row["complete"] else (s.get("best_spot") or None)
            if go:
                row["go"] = {k: go[k] for k in ("zone", "x", "y", "what", "fit") if go.get(k) is not None}
                if row["complete"]:
                    row["go"]["what"] = "turn in to " + str(s.get("turn_in_to"))
            if s["kind"] in ("dungeon", "group"):
                row["kind"] = s["kind"]
        logs.append(row)
    logs.sort(key=lambda r: (not r["complete"], (r.get("go") or {}).get("zone") != zone, r.get("level") or 0))
    out["quest_log"] = logs
    near = []
    if snap.get("mapID") is not None:
        for q in db.available_quests(w, zone, 2, limit=200):
            st = q.get("start")
            if not st or q["kind"] in ("dungeon", "group") or q["starts_from_item"] or (q["level"] or 0) < level - 4:
                continue
            d = ((st["x"] - (here["x"] or 0)) ** 2 + (st["y"] - (here["y"] or 0)) ** 2) ** 0.5
            near.append((round(d, 1), q))
        near.sort(key=lambda t: t[0])
    out["pick_up_nearby"] = [{"id": q["id"], "name": q["name"], "level": q["level"], "xp": q["xp"], "giver": q["giver"],
                              "at": at(q["start"]), "distance_map_pct": d} for d, q in near[:limit]]
    svc = {}
    fac = db.FACTION.get(snap.get("faction"))
    for key, query in (("innkeeper", "innkeeper"), ("flight_master", "flight master"), ("repair", "repair")):
        got = services_in(query, snap.get("mapID"), fac, here["x"], here["y"], n=1) if fac and snap.get("mapID") else []
        if got:
            svc[key] = {k: got[0][k] for k in ("name", "at", "distance_map_pct") if k in got[0]}
    if svc:
        out["nearest"] = svc
    with contextlib.suppress(Exception):  # no level data: skip
        out["best_zones"] = [{k: z[k] for k in ("zone", "solo_quests", "xp", "quest_levels")} for z in db.zone_overview(w, 3)]
    alerts = []
    age = char.get("synced_minutes_ago")
    if isinstance(age, (int, float)) and age > 60:
        alerts.append(f"synced {round(age)} minutes ago: ask the player to type /rob sync for fresh data")
    if isinstance(ps, dict) and ps.get("status") in ("finished", "outleveled", "none"):
        alerts.append(f"plan {ps.get('status')}: research and write the next plan (set_plan)")
    errs = char.get("errors") or []
    if errs:
        alerts.append(f"{len(errs)} addon errors captured: get_character shows them")
    fails = (char.get("selftest") or {}).get("fail")
    if fails:
        alerts.append(f"self-test: {fails} checks failed (get_character)")
    if isinstance(snap.get("bagsFree"), int) and snap["bagsFree"] <= 2:
        alerts.append("bags nearly full: item_info says what to sell or keep")
    if len(logs) >= 18:
        alerts.append(f"quest log {len(logs)}/20: drop gray or far-too-high quests")
    reports = char.get("wrong_spots") or []
    if reports:
        alerts.append(f"{len(reports)} spots marked wrong with /rob wrong: wrong_spots lists them")
    if alerts:
        out["alerts"] = alerts
    out["next"] = ("lookup(name) for any quest, NPC, item, zone or service; quest_details(ids or names) for one quest; "
                   "get_character for bags, spells, events; recommend_zones / set_plan to plan")
    return out
