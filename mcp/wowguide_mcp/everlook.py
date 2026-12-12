"""EverlookDB (https://everlookdb.com) - free WoW Forever database with a documented API
("JSON over HTTPS, no key needed for 5 requests a second").

Gives what Questie gives the arrow, from the current Forever build: quest giver / turn-in NPC
and where they stand, objective mobs with every spawn point, items with drop chances, chains,
levels. Data credits (shown by EverlookDB): game client, Blizzard API, EG Link (CC BY 4.0),
classic-db / CMaNGOS (GPL-3.0; spawns + drop rates are Classic estimates), AllTheThings (MIT).

Everything fetched is cached on disk (wowpaths.data_dir()/everlook_cache.json; misses expire
after a week, see cache.py) and requests are throttled below the published limit.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import wowpaths
from .cache import JsonCache

BASE = "https://everlookdb.com"
UA = "wow-forever-guide/0.1 (personal companion)"
CACHE = str(wowpaths.data_dir() / "everlook_cache.json")
MIN_GAP = 0.3  # seconds between requests (< 5/s)

_lock = threading.Lock()
_last = 0.0
_store = JsonCache(CACHE)


def _load() -> dict:
    """The whole cache (crawl progress counts)."""
    return _store.data()


def fetch(path: str, bad_request_ok: bool = False) -> dict | list | None:
    """GET a JSON path, throttled. None on 404. With bad_request_ok, a 400 comes back as
    {"error": <EverlookDB's message>} (its query API explains what to write instead)."""
    global _last
    with _lock:
        wait = MIN_GAP - (time.time() - _last)
        if wait > 0:
            time.sleep(wait)
        _last = time.time()
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 400 and bad_request_ok:
                try:
                    body = json.loads(e.read())
                except ValueError:
                    body = {}
                err = body.get("error") if isinstance(body, dict) else None
                return {"error": (err.get("message") if isinstance(err, dict) else err) or "EverlookDB could not read that query"}
            if e.code == 429 and attempt < 2:
                time.sleep(2 + attempt * 3)
                continue
            raise
    return None


SAVE_EVERY = 1  # bulk crawls raise this; the cache file gets big


def _cached(kind: str, key: str, path: str) -> dict | None:
    ok, value = _store.fresh(kind, key)
    if ok:
        return value
    value = fetch(path)  # outside any lock: other lookups go on meanwhile
    _store.put(kind, key, value)
    if _store.dirty >= SAVE_EVERY:
        _store.save()
    return value


def flush() -> None:
    _store.save()


def _lst(v, n=None) -> list:
    """Lists come back as lists, dicts or scalars depending on the record; always give a list."""
    if v is None:
        return []
    if isinstance(v, dict):
        v = list(v.values())
    elif not isinstance(v, list):
        v = [v]
    return v[:n] if n else v


def _pt(at, zone=None) -> dict | None:
    if not at:
        return None
    return {"zone": zone, "x": round(float(at[1]), 1), "y": round(float(at[2]), 1)}


def _players_pt(p) -> dict | None:
    # player recordings store map percent * 10
    if not p or p.get("x") is None:
        return None
    return {"zone": p.get("map_name"), "x": round(p["x"] / 10, 1), "y": round(p["y"] / 10, 1), "src": "players"}


def npc(npc_id: int) -> dict | None:
    """NPC: name, every known spawn point (zone, x, y), top item drops with chance."""
    j = _cached("npc", str(int(npc_id)), f"/npc/{int(npc_id)}.json")
    if not j:
        return None
    c = j.get("classic_db") or {}
    zones = c.get("at_zones") or []
    spawns = [_pt(a, zones[i] if i < len(zones) else None) for i, a in enumerate(c.get("at") or [])]
    drops = [{"item": d[0], "chance": d[1]} for d in _lst(c.get("drops"), 15)]
    return {"id": int(npc_id), "name": j.get("name"), "spawns": [s for s in spawns if s], "drops": drops,
            **npc_level(j), "url": j.get("url")}


RANKS = {0: None, 1: "elite", 2: "rare elite", 3: "boss", 4: "rare"}


def npc_level(j: dict) -> dict:
    """Level range and rank from an EverlookDB npc JSON. The Forever client's own numbers
    (game_client.level / maxlevel / classification) win over classic-db's (classic_db.lvl = [lo, hi],
    classic_db.rank). There is no classic_db.level (2026-12-12: the old code read that and always
    got None)."""
    g = j.get("game_client") or {}
    c = j.get("classic_db") or {}
    lo, hi = g.get("level"), g.get("maxlevel")
    src = "game_client"
    if not lo:
        lvl = c.get("lvl")
        if isinstance(lvl, (list, tuple)) and lvl:
            lo, hi = lvl[0], lvl[-1]
        elif isinstance(lvl, (int, float)):
            lo = lvl
        src = "classic_db"
    rank = g.get("classification") if g.get("classification") is not None else c.get("rank")
    rank_name = RANKS.get(rank, rank) if isinstance(rank, int) else rank
    return {"level": [lo, hi or lo] if lo else None, "rank": rank_name, "level_source": src if lo else None}


def item(item_id: int) -> dict | None:
    """Item: name, which mobs drop it (chance, level), objects/nodes it comes from, vendors."""
    j = _cached("item", str(int(item_id)), f"/item/{int(item_id)}.json")
    if not j:
        return None
    c = j.get("classic_db") or {}
    by = c.get("eg_dropped_by") or c.get("dropped_by") or []
    return {"id": int(item_id), "name": j.get("name"),
            "dropped_by": [{"name": d.get("name"), "npc": d.get("npc"), "chance": d.get("chance"),
                            "level": d.get("level"), "zone": d.get("map_name")} for d in _lst(by, 8)],
            "objects": _lst(c.get("node_spots"), 10), "sold_by": _lst(c.get("sold_by"), 5),
            "url": j.get("url")}


def _area(spawns: list[dict]) -> dict | None:
    """Summarise spawn points: the zone with most spawns, its centre and spread."""
    if not spawns:
        return None
    by: dict[str, list] = {}
    for s in spawns:
        by.setdefault(s.get("zone") or "?", []).append(s)
    zone, pts = max(by.items(), key=lambda kv: len(kv[1]))
    # densest camp: the spawn with most neighbours within R map units, centred on that group
    R = 6.0
    def near(p):
        return [q for q in pts if (q["x"] - p["x"]) ** 2 + (q["y"] - p["y"]) ** 2 <= R * R]
    camp = max((near(p) for p in pts), key=len)
    cx, cy = sum(q["x"] for q in camp) / len(camp), sum(q["y"] for q in camp) / len(camp)
    best = min(camp, key=lambda q: (q["x"] - cx) ** 2 + (q["y"] - cy) ** 2)
    xs, ys = [q["x"] for q in pts], [q["y"] for q in pts]
    return {"zone": zone, "x": best["x"], "y": best["y"], "spawns": len(spawns), "in_camp": len(camp),
            "spread": round(max(max(xs) - min(xs), max(ys) - min(ys)), 1),
            "other_zones": sorted(z for z in by if z != zone)}


def quest(qid: int, with_spawns: bool = True) -> dict | None:
    """Where everything for a quest is: giver, turn-in, objective mobs/items/objects with spawn
    areas, chain, levels. Coordinates are map percent (0-100) in the named zone."""
    j = _cached("quest", str(int(qid)), f"/quest/{int(qid)}.json")
    if not j:
        return None
    c = j.get("classic_db") or {}
    p = j.get("players") or {}
    g = j.get("game_client") or {}

    def ends(lst, players_at):
        out = []
        for e in lst or []:
            out.append({"name": e.get("name"), "npc": e.get("npc"), "object": e.get("object"),
                        **(_pt(e.get("at"), e.get("at_zone")) or {}), "src": e.get("src")})
        pa = _players_pt(players_at)
        if pa and out:
            out[0].update(recorded=pa)  # where real Forever players actually met them
        elif pa:
            out.append({"name": (p.get("from") or {}).get("name"), **pa})
        return out

    kill = []
    for k in c.get("kill") or []:
        e = {"name": k.get("name"), "npc": k.get("npc"), "count": k.get("count"), "level": k.get("level")}
        if with_spawns and k.get("npc"):
            n = npc(k["npc"])
            e["area"] = _area(n["spawns"]) if n else None
        kill.append(e)
    get = []  # items to collect ("need"); each with its best drop sources and where they spawn
    for it in c.get("need") or []:
        e = {"item": it.get("item"), "count": it.get("count")}
        drops = sorted(it.get("drops") or [], key=lambda d: -(d.get("chance") or 0))[:3]
        if not drops and with_spawns and it.get("item"):
            iv = item(it["item"])
            drops = iv["dropped_by"][:3] if iv else []
        out = []
        for d in drops:
            dd = {"name": d.get("name"), "npc": d.get("npc"), "chance": d.get("chance"), "level": d.get("level")}
            if with_spawns and d.get("npc"):
                n = npc(d["npc"])
                dd["area"] = _area(n["spawns"]) if n else None
            out.append(dd)
        e["dropped_by"] = out
        if it.get("objects"):
            e["objects"] = _lst(it["objects"], 6)
        get.append(e)
    names: dict = {}
    # player-recorded objectives ('item|10|Ghoul Fang') give the names, in the order of p['needs']
    for (iid, _cnt), o in zip(p.get("needs") or [], [x for x in (p.get("objectives") or []) if x.startswith("item|")], strict=False):
        names[iid] = o.split("|", 2)[2]
    for e in get:
        e["name"] = names.get(e["item"])
    provided = [{"item": it.get("item"), "count": it.get("count")} for it in c.get("get") or []]
    return {
        "id": int(qid), "name": j.get("name"), "zone": g.get("zone"), "level": c.get("level") or g.get("level"),
        "min_level": c.get("min") or g.get("reqlevel"), "faction": g.get("faction"),
        "xp": g.get("xp"), "chain": {"previous": c.get("prev") or g.get("previous") or None,
                                     "next": c.get("chain") or g.get("next") or None,
                                     "step": g.get("step"), "steps": g.get("steps")},
        "giver": ends(c.get("from"), p.get("from_at")),
        "turn_in": ends(c.get("to"), p.get("to_at")),
        "kill": kill, "collect": get, "provided_items": provided, "spots": _lst(c.get("spots")),
        "objectives_text": c.get("goal"), "source": c.get("source"), "build": j.get("build"),
        "url": j.get("url"),
    }


def check_waypoints(wps: list[dict], max_dist: float = 8.0) -> list[str]:
    """Warn when a waypoint isn't near where its quest's giver / objective / turn-in really is."""
    warns = []
    for i, w in enumerate(wps, 1):
        for key, field in (("pickup", "giver"), ("done", "kill"), ("turnin", "turn_in")):
            v = w.get(key)
            for qid in (v if isinstance(v, list) else [v] if v is not None else []):
                try:
                    q = quest(int(qid))
                except Exception:  # noqa: BLE001 - site down: no check, never block the plan
                    return warns
                if not q:
                    continue
                if field == "kill":
                    spots = [k["area"] for k in q["kill"] if k.get("area")]
                    spots += [d["area"] for g in q["collect"] for d in g.get("dropped_by", []) if d.get("area")]
                else:
                    spots = [e for e in q[field] if e.get("x") is not None]
                if not spots:
                    continue
                same = [s for s in spots if (s.get("zone") or "").lower() == (w.get("zone") or "").lower()]
                if not same:
                    warns.append(f"waypoint {i} ({w.get('title')!r}): {key}={qid} {q['name']!r} is in "
                                 f"{spots[0].get('zone')} ({spots[0]['x']}, {spots[0]['y']}), not {w.get('zone')}")
                    continue
                d = min(((s["x"] - float(w["x"])) ** 2 + (s["y"] - float(w["y"])) ** 2) ** 0.5 for s in same)
                if d > max_dist:
                    s = same[0]
                    warns.append(f"waypoint {i} ({w.get('title')!r}): {key}={qid} {q['name']!r} is at "
                                 f"({s['x']}, {s['y']}), {d:.0f} map units from ({w['x']}, {w['y']})")
                break
    return warns


# ---------------------------------------------------------------- search and query (API v1)
API = "/api/v1"
SEARCH_KINDS = ("item", "spell", "quest", "npc", "enchant")


def _abs(url):
    """Site-relative paths made absolute; absolute links kept only when they point at EverlookDB
    itself over https, so a search answer can't hand the AI a link to anywhere else."""
    if not isinstance(url, str):
        return None
    if url.startswith("/") and not url.startswith("//"):
        return BASE + url
    parts = urllib.parse.urlsplit(url)
    return url if parts.scheme == "https" and parts.hostname in ("everlookdb.com", "www.everlookdb.com") else None


def _matches(j) -> list:
    """The match list, whatever wrapper the API puts around it."""
    if isinstance(j, list):
        return j
    if isinstance(j, dict):
        for k in ("results", "matches", "items", "data", "rows"):
            if isinstance(j.get(k), list):
                return j[k]
    return []


def search(q: str, kind: str | None = None, limit: int = 20) -> list[dict]:
    """EverlookDB's name search (not fuzzy: words from the name). kind: item, spell, quest, npc, enchant.
    Each match: id, kind, name, a short detail and its page links (cached on disk)."""
    params = {"q": q.strip(), "limit": max(1, min(int(limit), 100))}
    if kind:
        params["kind"] = kind
    path = f"{API}/search?{urllib.parse.urlencode(params)}"
    out = []
    for m in _matches(_cached("search", path, path)):
        if not isinstance(m, dict):
            continue
        row = {k: v for k, v in m.items() if isinstance(v, (str, int, float, bool)) and v not in ("", None)}
        for k in ("url", "page", "md", "json"):
            if k in row:
                row[k] = _abs(row[k])
                if row[k] is None:
                    del row[k]
        links = m.get("links") or m.get("urls")
        if isinstance(links, dict):
            row["links"] = {k: u for k, u in ((k, _abs(v)) for k, v in links.items()) if u}
        if row.get("kind") and row.get("id") is not None:
            row.setdefault("page", f"{BASE}/{row['kind']}/{row['id']}")
        out.append(row)
    return out


def query(q: str, limit: int = 50) -> dict:
    """EverlookDB's query language, e.g. 'quests | where zone has westfall | sort by level | project
    name, level, xp, giver'. -> {columns, rows (at most `limit`), total, notes} or {error}.
    Not cached: the auction tables change all day."""
    j = fetch(f"{API}/query?{urllib.parse.urlencode({'q': q.strip(), 'format': 'json'})}", bad_request_ok=True)
    if not isinstance(j, dict):
        return {"error": "EverlookDB gave no answer for that query"}
    if "error" in j:
        return {"error": j["error"], "help": "Syntax: <table> | where <col> is/has/gt/lt <value> | sort by <col> [desc] | "
                "top N by <col> | project <col>, <col>. Tables: items, spells, quests, npcs, enchants."}
    rows = j.get("rows") or []
    out = {k: j[k] for k in ("columns", "total", "notes") if k in j}
    out["rows"] = rows[:limit]
    if len(rows) > limit:
        out["cut"] = f"showing {limit} of {len(rows)} rows; narrow the query or add 'take N'"
    return out


# Pages to open with the AI app's own web reader, or to show the player as the source.
# We link to Wowhead; we don't fetch it (the project's rule: no Wowhead scraping).
WOWHEAD_KINDS = ("quest", "item", "npc", "spell", "object", "zone")


def links(kind: str, ident: int) -> dict:
    i = int(ident)
    out = {}
    if kind in WOWHEAD_KINDS:
        out["wowhead"] = f"https://www.wowhead.com/forever/{kind}={i}"
    if kind in ("quest", "item", "npc", "spell", "zone"):
        out["everlookdb"] = f"{BASE}/{kind}/{i}"
        out["everlookdb_markdown"] = f"{BASE}/{kind}/{i}.md"
    return out
