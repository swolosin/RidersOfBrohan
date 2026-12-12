"""Add every mob that drops a quest item (writes RidersOfBrohan_Data/QuestieDrops.lua).

    python tools/import_questie_drops.py <QuestieDB>/data/Forever/foreverItemDB.lua <QuestieDB>/data/Forever/foreverNpcDB.lua

Why: EverlookDB's quest records list only the three likeliest droppers of a quest item. Murloc Eye
(My First Real Potion, Westfall) then only drops from level 28 Bluegill Raiders in the Wetlands, and
Turtle Meat (Soothing Turtle Bisque, Hillsbrad, level 31) only from level 49+ turtles. QuestieDB's
item table lists every dropper, and its NPC table has their levels and spawns, so the arrow can find
the camp at your level on the map you're on.

Source and confidence: QuestieDB (https://github.com/Questie/QuestieDB, GPL-3.0), files
data/Forever/foreverItemDB.lua (npcDrops) and foreverNpcDB.lua (levels, rank, spawns). Read as text
(regex), never executed. Questie gives no drop chances: the extra droppers carry none, and the
routing treats an unknown chance as DB.UNKNOWN_DROP. Levels are Classic-derived (see
import_npc_levels.py).

Output: a generated Lua file, loaded after Items/NPCs/NPCLevels and before API.lua, that adds
  extra droppers to ns.items[item].d (no chance),
  NPCs our data doesn't have to ns.npcs (name, spawns converted to UiMap ids, at most MAX_SPAWNS),
  their levels to ns.npcLevels when missing,
  quest givers and turn-ins our data names but has no record of (name, spawns if any), and
  quest items with no record (name only: crafted, bought or given items), so tools and tooltips can
  say who and what (2026-12-12 integrity sweep, tools/integrity.py). No date in the file: same input,
  same output.
tools/bake_db.py rewrites Items/NPCs but not this file, so it survives a re-bake; run this tool again
after a bake to pick up new quests.
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "RidersOfBrohan_Data"
OUT = DATA / "QuestieDrops.lua"
MAX_SPAWNS = 30
MAX_DROPPERS = 80

# Classic AreaTable zone ids -> UiMap ids, for zones our quests don't already pair up.
AREA_TO_MAP = {
    1: 1426, 3: 1418, 4: 1419, 8: 1435, 10: 1431, 11: 1437, 12: 1429, 14: 1411, 15: 1445, 16: 1447,
    17: 1413, 28: 1422, 33: 1434, 36: 1416, 38: 1432, 40: 1436, 41: 1430, 44: 1433, 45: 1417, 46: 1428,
    47: 1425, 51: 1427, 85: 1420, 130: 1421, 139: 1423, 141: 1438, 148: 1439, 215: 1412, 267: 1424,
    331: 1440, 357: 1444, 361: 1448, 400: 1441, 405: 1443, 406: 1442, 440: 1446, 490: 1449, 493: 1450,
    618: 1452, 1377: 1451, 1497: 1458, 1519: 1453, 1537: 1455, 1637: 1454, 1638: 1456, 1657: 1457,
}

STR = r"(?:'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|nil)"
NPC = re.compile(r"^\[(\d+)\] = \{(" + STR + r"),(?:\d+|nil),(?:\d+|nil),(\d+),(\d+),(\d+),(\{.*?\}\}|nil),", re.M)
ZONE = re.compile(r"\[(\d+)\]=\{((?:\{[-0-9.]+,[-0-9.]+\},?)*)\}")
PAIR = re.compile(r"\{([-0-9.]+),([-0-9.]+)\}")


def unquote(s: str) -> str:
    return s[1:-1].replace("\\'", "'").replace('\\"', '"')


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def our_data():
    quests = (DATA / "Quests.lua").read_text(encoding="utf-8")
    items = (DATA / "Items.lua").read_text(encoding="utf-8")
    npcs = (DATA / "NPCs.lua").read_text(encoding="utf-8")
    levels = (DATA / "NPCLevels.lua").read_text(encoding="utf-8")
    quest_items = set()
    for m in re.finditer(r"it=\{((?:\{\d+,\d+\},?)+)\}", quests):
        quest_items.update(int(i) for i in re.findall(r"\{(\d+),\d+\}", m.group(1)))
    have_drops = defaultdict(set)
    for line in items.splitlines():
        m = re.match(r"t\[(\d+)\]=", line)
        d = m and re.search(r"[{,]d=\{((?:\{\d+(?:,[0-9.e-]+)?\},?)*)\}", line)
        if d:
            have_drops[int(m.group(1))].update(int(n) for n in re.findall(r"\{(\d+)", d.group(1)))
    have_npcs = {int(i) for i in re.findall(r"^t\[(\d+)\]=", npcs, re.M)}
    have_items = {int(i) for i in re.findall(r"^t\[(\d+)\]=", items, re.M)}
    quest_npcs = {int(i) for i in re.findall(r"[{,][se]=(\d+)", quests)}
    have_levels = {int(i) for i in re.findall(r"^t\[(\d+)\]=", levels, re.M)}
    # area id -> map id, as our own quests pair them (z = area, sl = giver's map)
    pairs = defaultdict(Counter)
    for m in re.finditer(r",z=(\d+),.*?sl=\{(\d+),", quests):
        pairs[int(m.group(1))][int(m.group(2))] += 1
    area = dict(AREA_TO_MAP)
    for a, c in pairs.items():
        area.setdefault(a, c.most_common(1)[0][0])
    return quest_items, have_drops, have_npcs, have_levels, area, have_items, quest_npcs


LINE = re.compile(r"^\[(\d+)\] = \{(.*)\},$", re.M)


def fields(body: str) -> list[str]:
    """Top-level comma split of one Questie row (strings and nested tables kept whole)."""
    out, depth, cur, q = [], 0, [], None
    i = 0
    while i < len(body):
        ch = body[i]
        if q:
            cur.append(ch)
            if ch == "\\":
                cur.append(body[i + 1])
                i += 1
            elif ch == q:
                q = None
        elif ch in "'\"":
            q = ch
            cur.append(ch)
        elif ch == "{":
            depth += 1
            cur.append(ch)
        elif ch == "}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur))
    return out


def parse_items(text: str) -> dict[int, list[int]]:
    """item -> droppers, for items you get by killing mobs. Left out: items sold by vendors or
    picked from objects (herbs, chests), and world drops (more than MAX_DROPPERS droppers, like cloth,
    gems and potions): the arrow can't point at "any mob" usefully."""
    out = {}
    for m in LINE.finditer(text):
        f = fields(m.group(2))
        drops = f[1] if len(f) > 1 else "nil"
        if drops == "nil" or (len(f) > 2 and f[2] != "nil") or (len(f) > 13 and f[13] != "nil"):
            continue
        ids = [int(x) for x in drops.strip("{}").split(",") if x]
        if len(ids) <= MAX_DROPPERS:
            out[int(m.group(1))] = ids
    return out


def parse_npcs(text: str) -> dict[int, dict]:
    out = {}
    for m in NPC.finditer(text):
        nid, name, lo, hi, rank, spawns = m.groups()
        sp = []
        if spawns != "nil":
            for z in ZONE.finditer(spawns):
                for x, y in PAIR.findall(z.group(2)):
                    sp.append((int(z.group(1)), float(x), float(y)))
        out[int(nid)] = {"n": unquote(name) if name != "nil" else None, "lo": int(lo), "hi": int(hi),
                         "rank": int(rank), "sp": sp}
    return out


def sample(pts: list, n: int) -> list:
    if len(pts) <= n:
        return pts
    step = len(pts) / n
    return [pts[int(i * step)] for i in range(n)]


def item_names(text: str) -> dict[int, str]:
    out = {}
    for m in LINE.finditer(text):
        f = fields(m.group(2))
        if f and f[0] != "nil":
            out[int(m.group(1))] = unquote(f[0])
    return out


def build(item_text: str, npc_text: str) -> tuple[str, dict]:
    quest_items, have_drops, have_npcs, have_levels, area, have_items, quest_npcs = our_data()
    qitems = parse_items(item_text)
    qnpcs = parse_npcs(npc_text)
    extra_drops: dict[int, list[int]] = {}
    extra_npcs: dict[int, dict] = {}
    stats = Counter()
    for iid in sorted(quest_items):
        for nid in qitems.get(iid, []):
            if nid in have_drops.get(iid, set()):
                continue
            n = qnpcs.get(nid)
            if not n:
                stats["dropper not in Questie NPCs"] += 1
                continue
            if nid not in have_npcs and nid not in extra_npcs:
                pts = [(area[z], round(x, 1), round(y, 1)) for z, x, y in n["sp"] if z in area and 0 <= x <= 100 and 0 <= y <= 100]
                if not pts or not n["n"]:
                    stats["dropper with no spawns we can place"] += 1
                    continue
                extra_npcs[nid] = {"n": n["n"], "sp": sample(pts, MAX_SPAWNS)}
            extra_drops.setdefault(iid, []).append(nid)
            stats["droppers added"] += 1
    stats["items with more droppers"] = len(extra_drops)
    stats["new NPCs"] = len(extra_npcs)
    # quest givers / turn-ins with no record: Questie's name, and spawns when it has them
    for nid in sorted(quest_npcs - have_npcs - set(extra_npcs)):
        n = qnpcs.get(nid)
        if not n or not n["n"]:
            stats["quest NPC not in Questie either"] += 1
            continue
        pts = [(area[z], round(x, 1), round(y, 1)) for z, x, y in n["sp"] if z in area and 0 <= x <= 100 and 0 <= y <= 100]
        extra_npcs[nid] = {"n": n["n"], "sp": sample(pts, MAX_SPAWNS)}
        stats["quest NPCs added"] += 1
    names = item_names(item_text)
    extra_items = {iid: names[iid] for iid in sorted(quest_items - have_items) if names.get(iid)}
    stats["quest items added (name only)"] = len(extra_items)
    stats["quest items not in Questie either"] = len(quest_items - have_items) - len(extra_items)
    out = ["-- RidersOfBrohan_Data: extra droppers of quest items, quest NPCs and item names from QuestieDB",
           "-- data/Forever/foreverItemDB.lua + foreverNpcDB.lua (GPL-3.0). Generated by tools/import_questie_drops.py;",
           "-- do not edit. Adds to ns.items (.d with no drop chance, or a name), ns.npcs and ns.npcLevels; never replaces.",
           "local _, ns = ...", "local items, npcs, levels = ns.items or {}, ns.npcs or {}, ns.npcLevels or {}",
           "ns.items, ns.npcs, ns.npcLevels = items, npcs, levels", "local N = {}", "local L = {}", "local I = {}"]
    for nid in sorted(extra_npcs):
        n = extra_npcs[nid]
        if not n["sp"]:
            out.append(f"N[{nid}]={{n={lua_str(n['n'])},qd=true}}")
            continue
        sp = ",".join(f"{{{m},{x:g},{y:g}}}" for m, x, y in n["sp"])
        out.append(f"N[{nid}]={{n={lua_str(n['n'])},c={{{n['sp'][0][0]},{n['sp'][0][1]:g},{n['sp'][0][2]:g}}},sp={{{sp}}},qd=true}}")
    for iid, name in extra_items.items():
        out.append(f"I[{iid}]={{n={lua_str(name)}}}")
    level_ids = {nid for ids in extra_drops.values() for nid in ids} | set(extra_npcs)
    for nid in sorted(level_ids):
        n = qnpcs.get(nid)
        if nid not in have_levels and n and n["lo"] > 0 and n["hi"] >= n["lo"]:
            out.append(f"L[{nid}]={{{n['lo']},{n['hi']}{',' + str(n['rank']) if n['rank'] else ''}}}")
            stats["levels added"] += 1
    out.append("local D = {")
    for iid in sorted(extra_drops):
        out.append(f"[{iid}]={{{','.join(str(n) for n in extra_drops[iid])}}},")
    out += ["}",
            "for id, n in pairs(N) do if not npcs[id] then npcs[id] = n end end",
            "for id, l in pairs(L) do if not levels[id] then levels[id] = l end end",
            "for id, it in pairs(I) do if not items[id] then items[id] = it end end",
            "for iid, list in pairs(D) do",
            "\tlocal it = items[iid]",
            "\tif it then",
            "\t\tit.d = it.d or {}",
            "\t\tlocal seen = {}",
            "\t\tfor _, d in ipairs(it.d) do seen[d[1]] = true end",
            "\t\tfor _, nid in ipairs(list) do if not seen[nid] then it.d[#it.d + 1] = { nid } end end",
            "\tend",
            "end", ""]
    return "\n".join(out), dict(stats)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    text, stats = build(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"),
                        Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace"))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    for k, v in stats.items():
        print(f"{k}: {v}")
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
