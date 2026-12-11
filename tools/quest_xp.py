"""Forever quest XP and levels from QuestieDB's traced data (2.5M real sessions).

    python tools/quest_xp.py 98386 347 2923      # XP for quest IDs
    python tools/quest_xp.py --top 22 30         # best-XP quests with quest level 22-30

Source: _forever_/Interface/AddOns/QuestieDB/support/Forever/QuestXP/xpDB-traces.lua
(classic-derived fallback: xpDB-classic.lua). Values are the full XP (player at or under quest level).
"""
import argparse, re, sys
from pathlib import Path

import sys as _sys
from pathlib import Path as _P
_sys.path.insert(0, str(_P(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import wowpaths  # noqa: E402
ADDONS = wowpaths.wow_dir() / "Interface" / "AddOns"
XP_DIR = ADDONS / "QuestieDB/support/Forever/QuestXP"


def load():
    db = {}
    for name in ("xpDB-classic.lua", "xpDB-traces.lua"):  # traces override classic
        f = XP_DIR / name
        if not f.exists():
            continue
        for m in re.finditer(r"\[(\d+)\]\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*\}", f.read_text(encoding="utf-8", errors="ignore")):
            db[int(m.group(1))] = (int(m.group(2)), int(m.group(3)), name)
    return db


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--top", nargs=2, type=int, metavar=("MIN", "MAX"))
    a = ap.parse_args()
    db = load()
    if not db:
        sys.exit("QuestieDB XP files not found under " + str(XP_DIR))
    for qid in a.ids:
        lvl, xp, src = db.get(qid, (None, None, "unknown"))
        print(f"{qid}: level {lvl}, {xp} XP ({src})")
    if a.top:
        rows = sorted(((xp, q, lvl) for q, (lvl, xp, _) in db.items() if a.top[0] <= lvl <= a.top[1]), reverse=True)[:40]
        for xp, q, lvl in rows:
            print(f"{q:>6}  lvl {lvl:>2}  {xp:>6} XP")


if __name__ == "__main__":
    main()
