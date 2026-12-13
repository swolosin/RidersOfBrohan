"""Quest prerequisites the way the game checks them (writes RidersOfBrohan_Data/QuestieQuests.lua).

    python tools/import_questie_quests.py <QuestieDB>/data/Forever/foreverQuestDB.lua [--report out.md]
        [--classic <QuestieDB>/data/Classic/classicQuestDB.lua]

Why: EverlookDB gives one "previous" list per quest, and the routing reads it as "all of these".
For some quests the game wants any ONE of them. The Ashenvale Hunt (6383) lists three breadcrumbs
(235, 742, 6382); asking for all three meant the arrow never sent a Horde player there, and its
follow-ups (Sharptalon, Ursangous, Shadumbra) never came up either. EverlookDB also has no
"pick one" link: doing one of a pair of quests can lock the other out (exclusiveTo).

Source and confidence: QuestieDB (https://github.com/Questie/QuestieDB, GPL-3.0),
data/Forever/foreverQuestDB.lua: preQuestGroup (all needed), preQuestSingle (any one), exclusiveTo.
Read as text, never executed. It covers the classic quests (ids below 10000), not Forever's new
ones. In the 2026-12-12 spot check (docs/QA/spot-check-2026-12-12.md) its levels and required levels
matched ours on every one of 4,183 quests, but on a few quests it has the Alliance and Horde copies
swapped (A Lesson to Learn 26/27, the Felwood "Salve via" quests): the in-game data (outof.games, game
data 1.60.1) agrees with ours there. So a change is only taken when the quest's name matches ours,
its giver matches when both list one, and Questie's list doesn't contradict ours:
  - Questie says "any one of" a list that contains everything we have: preAny = that list
  - Questie asks for more (all of) and includes ours: pre = Questie's
  - we ask for more than Questie: pre/preAny = Questie's
  - we have none and Questie has some: add Questie's
  - exclusiveTo: ex = Questie's (the routing won't offer a quest once its partner is done or taken)
Everything else is left alone and listed in the report for a person to look at.

New in Forever (q.nf): QuestieDB's Classic Era quest list (data/Classic/classicQuestDB.lua) ends at
id 9665 and its Forever list has the same ids, so a quest of ours with a higher id is not a Classic Era
quest. The file sets nf on those (DB.NewInForever). Without --classic the Forever list's highest id is
used; if either list ever holds an id of 10000 or more (Questie started adding Forever quests), nothing
is tagged, since the cut-off would no longer mean "not in Classic Era". Lower ids that Questie doesn't
list are left untagged (old Classic ids). "Changed in Forever" has no offline signal and isn't tagged.

Output: a generated Lua file loaded after Quests.lua and before API.lua. bake_db.py doesn't touch it;
run this again after a bake.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_questie_drops import LINE, fields, unquote

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "RidersOfBrohan_Data"
OUT = DATA / "QuestieQuests.lua"


def ids(s: str) -> list[int]:
    """'{1,2}' -> [1, 2]; 'nil' -> []."""
    return [int(x) for x in re.findall(r"\d+", s)] if s and s != "nil" else []


def creatures(s: str) -> list[int]:
    """startedBy/finishedBy '{{264}}' or '{nil,{55}}' -> creature ids (first sub-table only)."""
    if not s or s == "nil":
        return []
    inner = s[1:-1]
    first = fields(inner)[0] if inner else "nil"
    return ids(first)


def parse_questie(text: str) -> dict[int, dict]:
    out = {}
    for m in LINE.finditer(text):
        f = fields(m.group(2))
        if len(f) < 13:
            continue
        def g(i, f=f):
            return f[i] if len(f) > i else "nil"
        out[int(m.group(1))] = {"n": unquote(f[0]) if f[0] != "nil" else None, "s": creatures(g(1)),
                                "group": ids(g(11)), "single": ids(g(12)), "ex": ids(g(15))}
    return out


def parse_ours() -> dict[int, dict]:
    out = {}
    for m in re.finditer(r"^t\[(\d+)\]=\{(.*)\}$", (DATA / "Quests.lua").read_text(encoding="utf-8"), re.M):
        b = m.group(2)
        n = re.search(r'(?:^|,)n="((?:[^"\\]|\\.)*)"', b)
        pre = re.search(r",pre=\{([\d,]*)\}", b)
        s = re.search(r",s=(\d+)", b)
        out[int(m.group(1))] = {"n": n and n.group(1).replace('\\"', '"'), "pre": ids(pre.group(1)) if pre else [],
                                "s": int(s.group(1)) if s else None}
    return out


def decide(ours: dict, q: dict):
    """-> (pre, preAny, why) to write, or None to leave the quest alone. pre/preAny None = clear."""
    o, grp, sgl = set(ours["pre"]), q["group"], q["single"]
    th = set(grp) | set(sgl)
    if not th or o == th and len(sgl) <= 1:
        return None
    if len(sgl) > 1 and o <= th:
        return (grp or None, sgl, "any one of")
    if o and o < set(grp):
        return (grp, None, "all of (more than ours)")
    if not o or o > th:
        if len(sgl) > 1:
            return (grp or None, sgl, "fewer than ours")
        return (sorted(set(grp) | set(sgl)), None, "added" if not o else "fewer than ours")
    return None


FOREVER_IDS = 10000  # Forever's own quests start at 60000+; a list reaching this has Forever quests in it


def classic_max(text: str) -> int | None:
    """Highest quest id in a QuestieDB quest list, or None when the list can't serve as the Classic cut-off."""
    got = [int(m.group(1)) for m in LINE.finditer(text)]
    if not got or max(got) >= FOREVER_IDS:
        return None
    return max(got)


def build(text: str):
    ours, theirs = parse_ours(), parse_questie(text)
    stats, rows, left = Counter(), [], []
    for qid in sorted(theirs):
        q, o = theirs[qid], ours.get(qid)
        if not o:
            stats["not in our data"] += 1
            continue
        if q["n"] != o["n"] or (q["s"] and o["s"] and o["s"] not in q["s"]):
            stats["skipped: name or giver differs"] += 1
            left.append((qid, o["n"], "name or giver differs", o["pre"], q["group"], q["single"]))
            continue
        d = decide(o, q)
        ex = [e for e in q["ex"] if e in ours]
        if d is None and set(o["pre"]) != set(q["group"]) | set(q["single"]) and (q["group"] or q["single"]):
            left.append((qid, o["n"], "prerequisites differ", o["pre"], q["group"], q["single"]))
            stats["left for review"] += 1
        if d or ex:
            rows.append((qid, o["n"], d, ex))
            if d:
                stats["prerequisites: " + d[2]] += 1
            if ex:
                stats["pick-one links"] += 1
    return rows, left, stats


def lua_list(v) -> str:
    return "nil" if v is None else "{" + ",".join(str(i) for i in v) + "}"


def write(rows, stats, path: Path = OUT, cmax: int | None = None) -> None:
    out = ["-- RidersOfBrohan_Data: quest prerequisites as the game checks them, from QuestieDB",
           "-- data/Forever/foreverQuestDB.lua (GPL-3.0). Generated by tools/import_questie_quests.py; do not edit.",
           "-- pre = all of these turned in, preAny = any one of them, ex = can't take it once one of these is done or taken.",
           "local _, ns = ...", "local t = ns.quests or {}",
           "local function S(id, pre, preAny, ex) local q = t[id] if not q then return end",
           "\tif pre ~= false then q.pre = pre end if preAny ~= false then q.preAny = preAny end if ex then q.ex = ex end end"]
    for qid, name, d, ex in rows:
        pre, any_ = (lua_list(d[0]), lua_list(d[1])) if d else ("false", "false")
        out.append(f"S({qid},{pre},{any_},{lua_list(ex) if ex else 'nil'}) -- {name}")
    out.append("-- " + ", ".join(f"{k}: {v}" for k, v in sorted(stats.items())))
    if cmax:
        out += [f"-- nf = new in Forever: id above {cmax}, the highest quest id in QuestieDB's Classic Era list.",
                f"local CLASSIC_MAX = {cmax}",
                "for id, q in pairs(t) do if id > CLASSIC_MAX then q.nf = true end end"]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("quest_db")
    ap.add_argument("--report", help="write the quests left for review here (markdown)")
    ap.add_argument("--classic", help="QuestieDB data/Classic/classicQuestDB.lua (cut-off for 'new in Forever')")
    a = ap.parse_args()
    text = Path(a.quest_db).read_text(encoding="utf-8", errors="replace")
    rows, left, stats = build(text)
    cmax = classic_max(text)
    if a.classic and cmax:
        cmax = classic_max(Path(a.classic).read_text(encoding="utf-8", errors="replace"))
    if cmax is None:
        print("new in Forever: not tagged (a QuestieDB quest list holds Forever-range ids)")
    write(rows, stats, cmax=cmax)
    if a.report:
        lines = ["| Quest | Why | Ours | Questie all of | Questie any of |", "|---|---|---|---|---|"]
        lines += [f"| {n} ({qid}) | {why} | {o} | {g} | {s} |" for qid, n, why, o, g, s in left]
        Path(a.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    for k, v in sorted(stats.items()):
        print(f"{k}: {v}")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
