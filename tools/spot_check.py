"""Compare our baked quest data with a hand-collected reference sample (outof.games Forever DB).

    uv run --directory mcp python ../tools/spot_check.py            # prints mismatches
    uv run --directory mcp python ../tools/spot_check.py --strict   # exit 1 on any mismatch

The reference is docs/QA/spot-check-reference.txt, one quest per line, read from
https://outof.games/realms/forever/quest/<id>/ (game data build shown in the last column):

    id|name|level|required level|faction|zone|giver#npc@x,y|ender#npc@x,y|objectives|xp|money|previous|next|race|build

Only fields that come straight from game data are compared: required level, giver and ender NPC ids,
XP, and previous/next links. outof.games derives its quest "level" from reward items, so the level
column is not compared (Wowhead's levels were checked by hand instead; see docs/QA/spot-check-2026-12-12.md).
"-" means the reference had no value; those are skipped.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp"))
from wowguide_mcp import db  # noqa: E402

REF = ROOT / "docs" / "QA" / "spot-check-reference.txt"


def _npc(field: str):
    if "#" not in field:
        return None
    v = field.split("#", 1)[1].split("@", 1)[0]
    return int(v) if v.isdigit() else None


def _ids(field: str) -> set[int]:
    return {int(x) for x in field.split(",") if x.strip().isdigit()}


def _list(v) -> set[int]:
    v = db._py(v)
    if v is None:
        return set()
    if isinstance(v, dict):
        v = list(v.values())
    return {int(x) for x in (v if isinstance(v, list) else [v])}


def main() -> int:
    _, ns = db._ns()
    rows, bad = 0, []
    for line in REF.read_text(encoding="utf-8").splitlines():
        p = line.split("|")
        if len(p) < 14 or not p[0].isdigit():
            continue
        rows += 1
        qid = int(p[0])
        q = ns.quests[qid]
        if q is None:
            bad.append(f"{qid} {p[1]}: not in our data")
            continue
        if p[3].isdigit() and q.min is not None and int(p[3]) != int(q.min):
            bad.append(f"{qid} {p[1]}: required level {q.min}, reference {p[3]}")
        g, e = _npc(p[6]), _npc(p[7])
        if g and q.s is not None and isinstance(q.s, (int, float)) and int(q.s) != g:
            bad.append(f"{qid} {p[1]}: giver {q.s}, reference {g}")
        if e and q.e is not None and int(q.e) != e:
            bad.append(f"{qid} {p[1]}: ender {q.e}, reference {e}")
        if p[9].isdigit() and q.xp and int(q.xp) != int(p[9]):
            bad.append(f"{qid} {p[1]}: xp {q.xp}, reference {p[9]}")
        prev = _ids(p[11])
        ours_prev = _list(q.pre) | _list(q.preAny)
        if prev and not prev <= ours_prev:
            bad.append(f"{qid} {p[1]}: previous {sorted(ours_prev)}, reference {sorted(prev)}")
        nxt = _ids(p[12])
        if nxt and not nxt <= _list(q.nx):
            bad.append(f"{qid} {p[1]}: next {sorted(_list(q.nx))}, reference {sorted(nxt)}")
    print(f"{rows} reference quests, {len(bad)} mismatches")
    for b in bad:
        print("  " + b)
    return 1 if bad and "--strict" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
