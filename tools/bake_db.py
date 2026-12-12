"""Bake the EverlookDB crawl into a compact Lua data addon (RidersOfBrohan_Data).

    uv run --directory mcp python ../tools/bake_db.py
    uv run --directory mcp python ../tools/bake_db.py --repair <foreverItemDB.lua> <foreverObjectDB.lua>

--repair re-applies this bake's object rules (no loot-container spots, object names) to the
Items.lua and Nodes.lua already baked, from QuestieDB's object spawns, when the EverlookDB cache
isn't at hand. It rewrites only the lines that change and is safe to re-run.

Inputs (from tools/crawl_everlook.py): <data_dir>/everlook_cache.json and
quests_bulk.json. Output: RidersOfBrohan_Data/{Quests,NPCs,Items,Meta}.lua.

Data credits (see RidersOfBrohan_Data/NOTICE.md): EverlookDB; WoW Forever game client / Blizzard API;
EG Link output (CC BY 4.0); classic-db (CMaNGOS, GPL-3.0); AllTheThings (MIT).
"""
from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "RidersOfBrohan_Data"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import wowpaths  # noqa: E402

CACHE = wowpaths.data_dir()

CLASS_TOKENS = {"Warrior": "WARRIOR", "Paladin": "PALADIN", "Hunter": "HUNTER", "Rogue": "ROGUE", "Priest": "PRIEST",
                "Shaman": "SHAMAN", "Mage": "MAGE", "Warlock": "WARLOCK", "Druid": "DRUID"}
MAX_SPAWNS = 40   # per NPC, enough for map pins; densest camp is computed separately
MAX_DROPS = 6


def lstr(s) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").replace("\r", "") + '"'


def lval(v) -> str:
    if v is None:
        return "nil"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) >= 1 else f"{v:.4f}".rstrip("0").rstrip(".")
    if isinstance(v, str):
        return lstr(v)
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(lval(x) for x in v) + "}"
    if isinstance(v, dict):
        parts = []
        for k, x in v.items():
            if x is None or x == [] or x == {}:
                continue
            key = k if isinstance(k, str) and re.fullmatch(r"[A-Za-z_]\w*", k) else f"[{lval(k)}]"
            parts.append(f"{key}={lval(x)}")
        return "{" + ",".join(parts) + "}"
    raise TypeError(type(v))


def ids(s) -> list[int]:
    if isinstance(s, list):
        return [int(x) for x in s if str(x).isdigit()]
    return [int(x) for x in re.findall(r"\d+", str(s or ""))]


def camp(points: list) -> tuple | None:
    """Densest camp: the spawn with most neighbours within 6 map units (same zone)."""
    if not points:
        return None
    zones = Counter(p[0] for p in points)
    z = zones.most_common(1)[0][0]
    pts = [p for p in points if p[0] == z]
    best = max(pts, key=lambda p: sum(1 for q in pts if (q[1] - p[1]) ** 2 + (q[2] - p[2]) ** 2 <= 36))
    near = [q for q in pts if (q[1] - best[1]) ** 2 + (q[2] - best[2]) ** 2 <= 36]
    return (z, round(sum(q[1] for q in near) / len(near), 1), round(sum(q[2] for q in near) / len(near), 1))


def loc(entry) -> list | None:
    at = (entry or {}).get("at")
    if isinstance(at, list) and len(at) == 3 and all(isinstance(x, (int, float)) for x in at):
        return [int(at[0]), round(float(at[1]), 1), round(float(at[2]), 1)]
    return None


def _pt3(p):
    if isinstance(p, list) and len(p) == 3 and all(isinstance(v, (int, float)) for v in p):
        return [int(p[0]), round(float(p[1]), 1), round(float(p[2]), 1)]


def object_spots(cdb: dict, qd: dict | None, fallback: str | None = None, names: dict | None = None,
                 chests: set | None = None, other_source: bool = False) -> list:
    """Where an item is picked up from objects (chests, crates, plants): [{name, map, x, y}], max 12.
    Sources: the quest record's need.objects [{name, at:[map,x,y]}], att_found_in [{name, at:[[map,x,y]..]}]
    and item node_spots {objId: [[map,x,y]..]}.

    node_spots lists every object whose loot holds the item, random-loot chests included; taking them
    blindly gave every item in a Battered Chest the chest's first 12 spawns, labelled with the item's own
    name (2026-12-12). So points are named after their object (names, from tools/data/item_objects.json)
    and loot containers (chests) are left out unless the item has no other source at all (no mob
    drops, no other object)."""
    names, chests = names or {}, chests or set()
    chest_names = {names[o] for o in chests if o in names}
    found, loot, seen = [], [], set()

    def add(dest, name, p):
        p = _pt3(p)
        if not p:
            return
        key = (p[0], round(p[1]), round(p[2]))
        if key in seen:
            return
        seen.add(key)
        dest.append({"n": name or "Object", "m": p[0], "x": p[1], "y": p[2]})

    for ob in (qd or {}).get("o") or []:
        at = ob.get("at")
        for p in (at if at and isinstance(at[0], list) else [at]):
            add(loot if ob.get("name") in chest_names else found, ob.get("name"), p)
    for ob in cdb.get("att_found_in") or []:
        if isinstance(ob, dict):
            for p in ob.get("at") or []:
                add(loot if ob.get("name") in chest_names else found, ob.get("name"), p)
    spots = cdb.get("node_spots")
    if isinstance(spots, dict):
        for oid in sorted(spots, key=lambda k: int(k) if str(k).isdigit() else 0):
            o = int(oid) if str(oid).isdigit() else None
            for p in spots[oid] or []:
                add(loot if o in chests else found, names.get(o) or fallback, p)
    out = found if (found or other_source) else loot
    return out[:12]


RANK_NUM = {"elite": 1, "rare elite": 2, "rareelite": 2, "boss": 3, "worldboss": 3, "rare": 4}


def level_of(raw: dict) -> tuple[int, int, int] | None:
    """(lo, hi, rank) from an EverlookDB npc record, via everlook.npc_level (same rules as the companion)."""
    from wowguide_mcp.everlook import npc_level
    info = npc_level(raw or {})
    if not info["level"]:
        return None
    lo, hi = (int(x) for x in info["level"])
    r = info["rank"]
    rank = r if isinstance(r, int) else RANK_NUM.get(str(r or "").lower().replace("_", " "), 0)
    return (lo, max(hi, lo), rank) if lo > 0 else None


def read_levels(path: Path) -> dict[int, tuple[int, int, int]]:
    """Rows of an existing NPCLevels.lua: t[id]={lo,hi[,rank]}."""
    if not path.exists():
        return {}
    return {int(m[1]): (int(m[2]), int(m[3]), int(m[4] or 0))
            for m in re.finditer(r"^t\[(\d+)\]=\{(\d+),(\d+)(?:,(\d+))?\}", path.read_text(encoding="utf-8"), re.M)}


def write_npc_levels(npcs: dict, raw_npcs: dict, stats) -> None:
    sys.path.insert(0, str(ROOT / "tools"))
    from import_npc_levels import OUT as LV
    from import_npc_levels import render
    old = read_levels(LV)
    out = {}
    for nid in npcs:
        lv = level_of(raw_npcs.get(str(nid)))
        if lv:
            out[nid] = lv
            stats["level_everlook"] += 1
        elif nid in old:
            out[nid] = old[nid]
            stats["level_questie"] += 1
    if out:
        LV.write_text(render(out, "EverlookDB, QuestieDB where EverlookDB has none"), encoding="utf-8", newline="\n")


def item_objects() -> tuple[dict, set]:
    """Object names and loot containers (tools/import_questie_objects.py); empty when the table is missing."""
    sys.path.insert(0, str(ROOT / "tools"))
    from import_questie_objects import load
    names, chests = load()
    if not names:
        print("tools/data/item_objects.json missing: object spots keep chests (run tools/import_questie_objects.py)")
    return names, chests


def baked_date(*inputs: Path) -> str:
    """The bake date comes from the newest input file, not the clock: same inputs, same output."""
    return time.strftime("%Y-%m-%d", time.gmtime(max(p.stat().st_mtime for p in inputs if p.exists())))


def main() -> int:
    cache = json.loads(Path(CACHE / "everlook_cache.json").read_text(encoding="utf-8"))
    bulk = json.loads(Path(CACHE / "quests_bulk.json").read_text(encoding="utf-8"))["data"]
    details = cache.get("quest", {})
    raw_npcs = cache.get("npc", {})
    raw_items = cache.get("item", {})
    quests, want_npcs, want_items = {}, set(), set()
    giver_info: dict = {}
    quest_drops: dict = {}  # itemID -> drops listed in the quest records  # quest givers / turn-ins: name, title and position from the quest records
    stats = Counter()
    for r in bulk:
        if r.get("internal"):
            stats["internal"] += 1
            continue
        qid = r["id"]
        q = {"n": r["name"], "l": r.get("level") or None, "r": r.get("reqlevel") or None}
        fac = r.get("faction")
        q["f"] = "A" if fac == "alliance" else "H" if fac == "horde" else None
        cls = [CLASS_TOKENS[c.strip()] for c in str(r.get("class") or "").split(",") if c.strip() in CLASS_TOKENS]
        q["c"] = cls or None
        races = [x.strip() for x in str(r.get("race") or "").split(",") if x.strip()]
        q["ra"] = races or None
        q["z"] = r.get("zone_id") or None
        q["xp"] = r.get("xp") or None
        q["pre"] = ids(r.get("previous")) or None
        q["nx"] = ids(r.get("next")) or None
        q["si"] = r.get("start_item") or None
        q["rep"] = True if r.get("repeat") == "yes" else None
        q["ev"] = True if r.get("event") == "yes" else None
        q["cat"] = r.get("category") or None
        q["s"] = r.get("giver_id") or None
        q["e"] = r.get("ender_id") or None
        if r.get("instance_map"):
            q["im"] = r["instance_map"]
        d = details.get(str(qid))
        if d:
            stats["detailed"] += 1
            cdb = d.get("classic_db") or {}
            pl = d.get("players") or {}
            frm = (cdb.get("from") or [{}])[0] if cdb.get("from") else {}
            to = (cdb.get("to") or [{}])[0] if cdb.get("to") else {}
            q["s"] = q["s"] or frm.get("npc") or (d.get("start") or {}).get("npc")
            q["e"] = q["e"] or to.get("npc") or (d.get("end") or {}).get("npc")
            q["sl"] = loc(frm)
            q["el"] = loc(to)
            if not q["sl"] and isinstance(pl.get("from_at"), dict) and pl["from_at"].get("map"):
                fa = pl["from_at"]
                q["sl"] = [fa["map"], round(fa["x"] / 10, 1), round(fa["y"] / 10, 1)]
            if not q["el"] and isinstance(pl.get("to_at"), dict) and pl["to_at"].get("map"):
                ta = pl["to_at"]
                q["el"] = [ta["map"], round(ta["x"] / 10, 1), round(ta["y"] / 10, 1)]
            kills = [[k["npc"], k.get("count") or 1] for k in (cdb.get("kill") or []) if isinstance(k, dict) and k.get("npc")]
            q["k"] = kills or None
            need = []
            names = {}
            for o in (pl.get("objectives") or []):
                parts = str(o).split("|")
                if len(parts) == 3 and parts[0] == "item":
                    names[len(names)] = parts[2]
            for idx, it in enumerate(cdb.get("need") or []):
                if isinstance(it, dict) and it.get("item"):
                    iid = it["item"]
                    need.append([iid, it.get("count") or 1])
                    want_items.add(iid)
                    # drop sources straight from the quest record (strongest per-quest info)
                    qd = quest_drops.setdefault(iid, {"n": None, "d": {}, "o": None})
                    qd["n"] = qd["n"] or it.get("name") or names.get(idx)
                    for dr in (it.get("drops") or []):
                        if isinstance(dr, dict) and dr.get("npc"):
                            qd["d"][dr["npc"]] = dr.get("chance")
                            want_npcs.add(dr["npc"])
                    if isinstance(it.get("objects"), list):
                        qd["o"] = (qd["o"] or []) + [{"name": ob.get("name"), "at": ob.get("at")} for ob in it["objects"] if isinstance(ob, dict)]
            q["it"] = need or None
            q["g"] = cdb.get("goal") or None
            q["min"] = q["r"] or cdb.get("min")
            if not q["l"]:
                q["l"] = cdb.get("level")
            for k in kills:
                want_npcs.add(k[0])
            for who, where in ((frm, q["sl"]), (to, q["el"])):
                if who.get("npc") and who.get("name"):
                    giver_info.setdefault(who["npc"], {"n": who["name"], "t": who.get("title"), "c": where})
        else:
            stats["index_only"] += 1
        for key in ("s", "e"):
            if q.get(key):
                want_npcs.add(q[key])
        quests[qid] = q
    # NPCs
    npcs = {}
    for nid in sorted(want_npcs):
        raw = raw_npcs.get(str(nid))
        if not raw:
            if nid in giver_info:
                npcs[nid] = giver_info[nid]
                stats["npc_from_quest"] += 1
            else:
                stats["npc_missing"] += 1
            continue
        cdb = raw.get("classic_db") or {}
        pts = [[int(p[0]), round(float(p[1]), 1), round(float(p[2]), 1)] for p in (cdb.get("at") or [])
               if isinstance(p, list) and len(p) == 3 and isinstance(p[1], (int, float))]
        c = camp(pts)
        npcs[nid] = {"n": raw.get("name") or cdb.get("name"), "c": list(c) if c else None,
                     "sp": list(pts[:MAX_SPAWNS]) or None}
        stats["npc"] += 1
    # items: who drops them (for collect objectives)
    items = {}
    obj_names, chests = item_objects()
    for iid in sorted(want_items):
        raw = raw_items.get(str(iid)) or {}
        qd = quest_drops.get(iid)
        if not raw and not (qd and (qd["d"] or qd["o"] or qd["n"])):
            stats["item_missing"] += 1
            continue
        cdb = raw.get("classic_db") or {}
        drops = []
        if qd:
            for npc, ch in sorted(qd["d"].items(), key=lambda kv: -(kv[1] or 0))[:MAX_DROPS]:
                drops.append([npc, round(float(ch), 3) if isinstance(ch, (int, float)) else None])
        for dby in ([] if drops else (cdb.get("dropped_by") or [])[:MAX_DROPS]):
            if isinstance(dby, list) and dby and isinstance(dby[0], int):
                drops.append([dby[0], round(float(dby[1]), 3) if len(dby) > 1 and isinstance(dby[1], (int, float)) else None])
            elif isinstance(dby, dict) and dby.get("npc"):
                drops.append([dby["npc"], dby.get("chance")])
        for dr in drops:
            if dr[0] not in npcs and raw_npcs.get(str(dr[0])):
                rn = raw_npcs[str(dr[0])]
                pts = [[int(p[0]), round(float(p[1]), 1), round(float(p[2]), 1)] for p in ((rn.get("classic_db") or {}).get("at") or [])
                       if isinstance(p, list) and len(p) == 3 and isinstance(p[1], (int, float))]
                c = camp(pts)
                npcs[dr[0]] = {"n": rn.get("name"), "c": list(c) if c else None, "sp": pts[:MAX_SPAWNS] or None}
        # an item with no source still gets its name (quest objectives, tooltips): crafted, bought, given
        items[iid] = {"n": raw.get("name") or cdb.get("name") or (qd and qd["n"]), "d": drops or None,
                      "o": object_spots(cdb, qd, raw.get("name"), obj_names, chests, bool(drops)) or None}
        stats["item"] += 1

    OUT.mkdir(exist_ok=True)
    build = bulk and cache.get("quest") and next(iter(details.values()), {}).get("build")
    baked = baked_date(CACHE / "everlook_cache.json", CACHE / "quests_bulk.json")
    header = f"-- RidersOfBrohan_Data: baked {baked} from EverlookDB (build {build}). Generated by tools/bake_db.py; do not edit.\n"

    def write(name, var, table):
        with open(OUT / name, "w", encoding="utf-8", newline="\n") as f:
            f.write(header + "local _, ns = ...\nlocal t = {}\nns." + var + " = t\n")
            for k in sorted(table):
                f.write(f"t[{k}]={lval(table[k])}\n")
    # service NPCs: trainers, vendors, flight masters, innkeepers, bankers... (tools/crawl_services.py)
    services = {}
    bulk_npcs_path = CACHE / "npcs_bulk.json"
    if bulk_npcs_path.exists():
        for r in json.loads(Path(bulk_npcs_path).read_text(encoding="utf-8"))["data"]:
            sv = [x.strip() for x in str(r.get("services") or "").split(",") if x.strip() and x.strip() != "quests"]
            if r.get("internal") or not sv:
                continue
            raw = raw_npcs.get(str(r["id"]))
            cdb = (raw or {}).get("classic_db") or {}
            pts = [[int(p[0]), round(float(p[1]), 1), round(float(p[2]), 1)] for p in (cdb.get("at") or [])
                   if isinstance(p, list) and len(p) == 3 and isinstance(p[1], (int, float))]
            if not pts:
                stats["service_no_location"] += 1
                continue
            react = cdb.get("react") or []
            friendly = [f for f, rr in zip(("A", "H"), react, strict=False) if rr == "friendly"]
            services[r["id"]] = {"n": r["name"], "t": r.get("title") or None, "sv": sv, "tr": r.get("trains") or None,
                                 "se": r.get("sells") or None, "f": friendly or None, "c": pts[0]}
            stats["service"] += 1
    write("Services.lua", "services", services)
    # gathering nodes: kind -> mapID -> list of {name, x, y} (percent), near-duplicates merged
    sys.path.insert(0, str(ROOT / "tools"))
    from crawl_nodes import NODES
    nodes: dict = {"herb": {}, "mine": {}}
    for iid, (kind, name) in NODES.items():
        raw = raw_items.get(str(iid))
        spots = ((raw or {}).get("classic_db") or {}).get("node_spots") or {}
        # loot containers (a chest that also holds herbs) aren't herb or ore nodes
        for oid in (sorted(spots, key=lambda k: int(k) if str(k).isdigit() else 0) if isinstance(spots, dict) else [None]):
            if oid is not None and str(oid).isdigit() and int(oid) in chests:
                stats["node_spots_from_containers"] += 1
                continue
            pts = spots[oid] if oid is not None else spots
            for p in pts or []:
                if not (isinstance(p, list) and len(p) == 3 and isinstance(p[1], (int, float))):
                    continue
                lst = nodes[kind].setdefault(int(p[0]), [])
                x, y = round(float(p[1]), 1), round(float(p[2]), 1)
                if any(n[0] == name and abs(n[1] - x) < 1.5 and abs(n[2] - y) < 1.5 for n in lst):
                    continue
                lst.append([name, x, y])
                stats["node_" + kind] += 1
    names_for_reagents: dict = {}
    # profession recipes (spells_bulk.json + items_bulk.json from everlookdb.com/downloads/)
    recipes: dict = {}
    sp_path, it_path = CACHE / "spells_bulk.json", CACHE / "items_bulk.json"
    if sp_path.exists() and it_path.exists():
        bulk_items = {r["id"]: r for r in json.loads(Path(it_path).read_text(encoding="utf-8"))["data"]}
        profs = {"Alchemy", "Blacksmithing", "Cooking", "Enchanting", "Engineering", "Leatherworking", "Tailoring",
                 "First Aid", "Mining", "Poisons"}
        for r in json.loads(Path(sp_path).read_text(encoding="utf-8"))["data"]:
            if r.get("internal") or r.get("skill") not in profs or not (r.get("creates") or r.get("reagent_ids")):
                continue
            reag = []
            for part in str(r.get("reagent_ids") or "").split(","):
                if ":" in part:
                    a, b = part.split(":", 1)
                    if a.strip().isdigit():
                        reag.append([int(a), int(b) if b.strip().isdigit() else 1])
            rec = {"n": r["name"], "cr": r.get("creates") or None, "re": reag or None,
                   "s": [r.get("skillrank") or 0, r.get("yellow") or 0, r.get("green") or 0, r.get("gray") or 0],
                   "src": r.get("source") or None, "tc": r.get("train_cost") or None}
            ri = r.get("recipe") or 0
            if ri and ri in bulk_items:
                bi = bulk_items[ri]
                vend = [int(x.split(":")[1]) for x in str(bi.get("source_ids") or "").split(",") if x.strip().startswith("vendor:")]
                rec["ri"] = ri
                rec["rs"] = bi.get("source") or None
                rec["rv"] = vend[:6] or None
                rec["rp"] = bi.get("buy") or None
            for rid, _ in reag:
                if rid not in names_for_reagents and rid in bulk_items:
                    names_for_reagents[rid] = bulk_items[rid]["name"]
            if rec["cr"] and rec["cr"] in bulk_items:
                names_for_reagents[rec["cr"]] = bulk_items[rec["cr"]]["name"]
            recipes.setdefault(r["skill"], {})[r["id"]] = rec
            stats["recipe"] += 1
    with open(OUT / "Recipes.lua", "w", encoding="utf-8", newline="\n") as f:
        f.write(header + "local _, ns = ...\nlocal t = {}\nns.recipes = t\nns.itemNames = {}\n")
        for prof in sorted(recipes):
            f.write(f"t[{lval(prof)}]={{}}\n")
            for sid in sorted(recipes[prof]):
                f.write(f"t[{lval(prof)}][{sid}]={lval(recipes[prof][sid])}\n")
        for iid in sorted(names_for_reagents):
            f.write(f"ns.itemNames[{iid}]={lval(names_for_reagents[iid])}\n")
    with open(OUT / "Nodes.lua", "w", encoding="utf-8", newline="\n") as f:
        f.write(header + "local _, ns = ...\nlocal t = { herb = {}, mine = {} }\nns.nodes = t\n")
        for kind in ("herb", "mine"):
            for m in sorted(nodes[kind]):
                f.write(f"t.{kind}[{m}]={lval(nodes[kind][m])}\n")
    # mob levels: EverlookDB (Forever client numbers first), then whatever tools/import_npc_levels.py
    # already wrote from QuestieDB for NPCs the cache has no level for
    write_npc_levels(npcs, raw_npcs, stats)
    write("Quests.lua", "quests", quests)
    write("NPCs.lua", "npcs", npcs)
    write("Items.lua", "items", items)
    # uiMap ID -> zone name, from every {map, map_name} pair in the quest records
    zones: Counter = Counter()
    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("map"), int) and o.get("map_name"):
                zones[(o["map"], o["map_name"])] += 1
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for raw in details.values():
        walk((raw or {}).get("classic_db") or {})
    zone_names: dict = {}
    for (m, name), _ in zones.most_common():
        zone_names.setdefault(m, name)
    with open(OUT / "Meta.lua", "w", encoding="utf-8", newline="\n") as f:
        f.write(header + "local _, ns = ...\nns.meta = " + lval({"build": build, "baked": baked,
                "quests": len(quests), "detailed": stats["detailed"], "npcs": len(npcs), "items": len(items)}) + "\n")
        f.write("ns.zones = " + lval(dict(sorted(zone_names.items()))) + "\n")
    # The core addon needs the same table without loading the (LoadOnDemand) data addon: it turns a
    # uiMapID into the English zone name our data is keyed by, so non-English clients match too.
    write_zone_ids(zone_names, header)
    print(dict(stats), {p.name: round(p.stat().st_size / 1e6, 2) for p in OUT.glob("*.lua")})
    return 0


def write_zone_ids(zone_names: dict, header: str) -> None:
    path = ROOT / "RidersOfBrohan" / "Data" / "ZoneIDs.lua"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(header.replace("RidersOfBrohan_Data:", "RidersOfBrohan:", 1) + "-- uiMapID -> English zone name. The game shows zone names in the client's language;\n"
                "-- RidersOfBrohan's data is keyed by the English names, so Map.Key() uses this table.\n"
                "local _, ns = ...\nns.ZoneIDs = " + lval(dict(sorted(zone_names.items()))) + "\n")


REPAIR_NEAR = 1.0  # map units: a baked point "is" a Questie object spawn when this close on the same map


def repair(item_db: Path, object_db: Path) -> int:
    """Rewrite Items.lua object spots and Nodes.lua points baked before the loot-container rule.

    Items, for an item QuestieDB knows the objects of: a point on a spawn of one of its objects goes
    (on a chest: it was never a pick-up spot; on a real object: it comes back named). Points Questie
    can't place stay (its item table lists only quest-relevant objects; Purple Lotus has no herb node
    there), and the spawns of its objects that aren't loot containers fill up to 12, named after the
    object. Points labelled with the item's own name came from node_spots in one block; when half or
    more of those not on a real object sit on a chest (any loot container: the block may be copied
    from one Questie doesn't list for this item), it was a copied chest list and goes whole (its last
    spawns may be ones Questie doesn't place). A second run changes nothing. An item
    left with no source at all keeps what it had. Nodes: a point on a container spawn of that herb or ore, and on none of its
    real nodes, goes."""
    from lupa import lua51
    sys.path.insert(0, str(ROOT / "tools"))
    from crawl_nodes import NODES
    from import_questie_drops import our_data, sample
    from import_questie_objects import containers, parse_object_drops, parse_objects
    drops = parse_object_drops(item_db.read_text(encoding="utf-8", errors="replace"))
    objs = parse_objects(object_db.read_text(encoding="utf-8", errors="replace"))
    chests = containers(drops, {o: v[0] for o, v in objs.items()})
    area = our_data()[4]
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    stats = Counter()

    def spawns(oids):
        out, seen = [], set()
        for o in sorted(oids):
            name, sp = objs.get(o, (None, []))
            for z, x, y in sp:
                if z in area and 0 <= x <= 100 and 0 <= y <= 100:
                    key = (area[z], round(x), round(y))
                    if key not in seen:
                        seen.add(key)
                        out.append((name or "Object", area[z], round(x, 1), round(y, 1)))
        return out

    all_loot = spawns(chests)

    def near(m, x, y, sp):
        return any(s[1] == m and abs(s[2] - x) <= REPAIR_NEAR and abs(s[3] - y) <= REPAIR_NEAR for s in sp)

    def py(v):
        if lua51.lua_type(v) != "table":
            return v
        keys = list(v.keys())
        if keys == list(range(1, len(keys) + 1)):
            return [py(v[k]) for k in keys]
        return {k: py(x) for k, x in v.items()}

    path = OUT / "Items.lua"
    lines = path.read_text(encoding="utf-8").split("\n")
    parsed = []
    for i, line in enumerate(lines):
        m = re.match(r"t\[(\d+)\]=(.*)$", line)
        if not m or ",o={" not in line and "{o={" not in line:
            continue
        iid, it = int(m.group(1)), py(lua.execute("return " + m.group(2)))
        it = {k: it.get(k) for k in ("n", "d", "o")}
        it["o"] = [{k: e.get(k) for k in ("n", "m", "x", "y")} for e in it["o"] or []] or None
        if lval(it) != m.group(2):
            stats["items_skipped_unparsed"] += 1
            continue
        parsed.append((i, iid, it))

    def own_block(it):
        return tuple((e["m"], e["x"], e["y"]) for e in it["o"] if e["n"] == it["n"])
    # the same own-name block on several items: node_spots of an object they share that the source
    # didn't name (a chest Questie doesn't list for them); it says nothing about any one item
    blocks = Counter(own_block(it) for _, _, it in parsed if len(own_block(it)) >= 4)
    for i, iid, it in parsed:
        oids = drops.get(iid) or []
        good = spawns([o for o in oids if o not in chests])
        loot = spawns([o for o in oids if o in chests])
        block = [e for e in it["o"] if e["n"] == it["n"] and not near(e["m"], e["x"], e["y"], good)]
        copied = (len(block) >= 2 and 2 * sum(near(e["m"], e["x"], e["y"], all_loot) for e in block) >= len(block)) \
            or blocks[own_block(it)] > 1
        keep = [e for e in it["o"] if not near(e["m"], e["x"], e["y"], loot + good) and not (copied and e["n"] == it["n"])]
        seen = {(e["m"], round(e["x"]), round(e["y"])) for e in keep}
        fill = [s for s in good if (s[1], round(s[2]), round(s[3])) not in seen]
        room = max(0, 12 - len(keep))
        keep += [{"n": n, "m": mm, "x": x, "y": y} for n, mm, x, y in (sample(fill, room) if room else [])]
        if not keep and not it["d"]:
            stats["items_only_source_kept"] += 1
            continue
        new = dict(it, o=keep or None)
        if new != it:
            lines[i] = f"t[{iid}]={lval(new)}"
            stats["items_repaired"] += 1
            stats["item_points_before"] += len(it["o"])
            stats["item_points_after"] += len(keep)
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")

    by_name = {name: iid for iid, (_, name) in NODES.items()}
    path = OUT / "Nodes.lua"
    lines = path.read_text(encoding="utf-8").split("\n")
    for i, line in enumerate(lines):
        m = re.match(r"t\.(herb|mine)\[(\d+)\]=(.*)$", line)
        if not m:
            continue
        mp, pts = int(m.group(2)), py(lua.execute("return " + m.group(3)))
        if lval(pts) != m.group(3):
            stats["nodes_skipped_unparsed"] += 1
            continue
        keep = []
        for n, x, y in pts:
            oids = drops.get(by_name.get(n), [])
            loot, good = spawns([o for o in oids if o in chests]), spawns([o for o in oids if o not in chests])
            if near(mp, x, y, loot) and not near(mp, x, y, good):
                stats["node_points_removed"] += 1
                continue
            keep.append([n, x, y])
        if keep != pts:
            lines[i] = f"t.{m.group(1)}[{mp}]={lval(keep)}"
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(dict(stats))
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--repair":
        sys.exit(repair(Path(sys.argv[2]), Path(sys.argv[3])))
    sys.exit(main())
