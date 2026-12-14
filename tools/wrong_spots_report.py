"""Turn /rob wrong reports into a data-fix checklist (Markdown). No network calls.

Players type /rob wrong [note] in game when the arrow points at a spot that's wrong for WoW: Forever
(the quest giver isn't there, the camp is empty, the item doesn't drop). The reports live in the
account's SavedVariables (RidersOfBrohanDB.wrongSpots). This script reads one or more of those
files (players can send theirs), or the JSON that tools/read_state.py prints, merges reports of the
same quest + kind within 40 yards, puts each next to what our baked data says, and suggests the fix.

Usage (from the repo):
  uv run --directory mcp python ../tools/wrong_spots_report.py <file> [<file> ...] [--min 1]
    <file> = WTF/Account/<account>/SavedVariables/RidersOfBrohan.lua, a character's file (its
             account file is found next to it), or JSON from read_state.py (--all or not)
  With no file: every account under the detected WoW folder.

The output is a checklist, not a fix: every line still needs a Forever source before it goes into
RidersOfBrohan_Data/Fixes.lua (see docs/DATA_SOURCES.md, "Player reports"). Notes are the players'
own words: don't commit them, and never commit account or character names.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import db, game, wowpaths

STRONG_YARDS = 60  # a report from a player standing this close to the spot counts as "was there"


def reports_from(obj) -> list[dict]:
    """Every /rob wrong report inside a loaded SavedVariables dict or read_state JSON."""
    out: list[dict] = []
    if isinstance(obj, list):
        if all(isinstance(r, dict) and "kind" in r and "mapID" in r for r in obj):
            return list(obj)
        for x in obj:
            out += reports_from(x)
        return out
    if not isinstance(obj, dict):
        return out
    for key in ("wrongSpots", "wrong_spots"):
        got = obj.get(key)
        if isinstance(got, dict):
            got = list(got.values())
        if isinstance(got, list):
            out += [r for r in got if isinstance(r, dict) and "mapID" in r]
    for key in ("RidersOfBrohanDB", "account", "characters"):
        if key in obj:
            sub = obj[key]
            out += reports_from(list(sub.values()) if key == "account" and isinstance(sub, dict) else sub)
    return out


def dedupe(reports: list[dict]) -> list[dict]:
    """The same report read twice (account file and read_state JSON) counts once."""
    seen, out = set(), []
    for r in reports:
        k = (r.get("questID"), r.get("kind"), r.get("mapID"), r.get("x"), r.get("y"), r.get("time"))
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def group(reports: list[dict]) -> list[dict]:
    """Reports of the same quest and kind within 40 yards of the group's first report, most reports first."""
    groups: list[dict] = []
    for r in sorted(reports, key=lambda r: r.get("time") or 0):
        for g in groups:
            first = g["reports"][0]
            if first.get("questID") == r.get("questID") and first.get("kind") == r.get("kind") and \
                    db.wrong_near([first], r.get("questID"), r.get("kind"), r.get("mapID"), r.get("x"), r.get("y")):
                g["reports"].append(r)
                break
        else:
            groups.append({"questID": r.get("questID"), "kind": r.get("kind"), "mapID": r.get("mapID"),
                           "x": r.get("x"), "y": r.get("y"), "reports": [r]})
    for g in groups:
        near = [r for r in g["reports"] if isinstance(r.get("distance"), (int, float)) and r["distance"] <= STRONG_YARDS]
        g["was_there"] = len(near)
        g["strength"] = "strong" if len(near) >= 2 else ("one report" if near else "weak: nobody reported from the spot")
    groups.sort(key=lambda g: (-g["was_there"], -len(g["reports"]), g["questID"] or 0))
    return groups


def data_says(g: dict) -> str:
    """What our baked data has for this quest and kind, in one line."""
    qid, kind = g["questID"], g["kind"]
    if not isinstance(qid, int):
        return "no quest (a plan step): check the plan that sent the player there"
    q = db.quest_summary(qid)
    if not q:
        return f"quest {qid} isn't in our data"
    if kind in ("giver", "turnin", "plan"):
        loc, who = (q["start"], q["giver"]) if kind == "giver" else (q["end"], q["turn_in_to"])
        if kind == "plan":
            return f"plan step for {q['name']}: giver {q['giver']} at {_at(q['start'])}, turn-in {q['turn_in_to']} at {_at(q['end'])}"
        return f"{who or 'NPC ?'} at {_at(loc)}"
    spots = db.objective_spots(qid, None, 50)
    near = [s for s in spots if db.wrong_near(g["reports"][:1], qid, "objective", s["mapID"], s["x"], s["y"])]
    others = len(spots) - len(near)
    what = ", ".join(sorted({f"{s['what']} ({s['how']})" for s in near})) or "no camp of ours within 40 yards"
    return f"{what}; {others} other spot(s) in our data"


def _at(loc) -> str:
    return f"{loc['zone']} {loc['x']}, {loc['y']}" if loc else "no position"


FIX_HINT = {
    "giver": 'verify, then Fix({id}, "sl", {{ {map}, x, y }}) with the right spot (or "pre" if a prerequisite hides it)',
    "turnin": 'verify, then Fix({id}, "el", {{ {map}, x, y }}) with the right spot',
    "objective": "verify; a mob or drop that isn't there is a bake/source problem: note it in docs/QA/results and tell EverlookDB/Questie",
    "plan": "the AI's coordinates: compare with quest_spots / quest_details; nothing to fix in the data unless those agree with the plan",
}


def markdown(groups: list[dict], min_reports: int = 1) -> str:
    lines = ["# /rob wrong reports", "",
             f"{sum(len(g['reports']) for g in groups)} report(s) in {len(groups)} spot(s). Player reports, not data:",
             "every fix needs a Forever source and a date, marked UNCONFIRMED (docs/DATA_SOURCES.md).", ""]
    for g in groups:
        if len(g["reports"]) < min_reports:
            continue
        q = db.quest_summary(g["questID"]) if isinstance(g["questID"], int) else None
        title = f"{g['questID']} {q['name']}" if q else str(g["questID"] or "(no quest)")
        lines.append(f"## {title}: {g['kind']} at {db.zone_name(g['mapID']) or g['mapID']} {g['x']}, {g['y']}"
                     f" - {len(g['reports'])} report(s), {g['strength']}")
        lines.append(f"- our data: {data_says(g)}")
        for r in g["reports"]:
            when = time.strftime("%Y-%m-%d", time.localtime(r["time"])) if isinstance(r.get("time"), (int, float)) else "?"
            bits = [when, f"v{r.get('version') or '?'}", f"level {r.get('level') or '?'}", r.get("faction") or "?",
                    f"{r['distance']} yd away" if isinstance(r.get("distance"), (int, float)) else "distance ?"]
            lines.append(f"- report: {', '.join(bits)}" + (f" - note: {r['note']}" if r.get("note") else ""))
        hint = FIX_HINT.get(g["kind"], "verify against a Forever source")
        lines.append(f"- next: {hint.format(id=g['questID'], map=g['mapID'])}")
        lines.append("")
    return "\n".join(lines)


def load(path: str) -> list[dict]:
    p = Path(path)
    if p.suffix.lower() == ".json":
        return reports_from(json.loads(p.read_text(encoding="utf-8")))
    got = reports_from(game.load_saved_vars(p))
    if not got and "RidersOfBrohanCharDB" in p.read_text(encoding="utf-8", errors="replace"):
        acct = game.account_file(p)  # a character's file: the reports are in the account file next to it
        if acct.exists():
            got = reports_from(game.load_saved_vars(acct))
    return got


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--min", type=int, default=1, help="only spots with at least this many reports")
    args = ap.parse_args()
    files = args.files or glob.glob(os.path.join(glob.escape(str(wowpaths.ci_path(game.WOW, "WTF", "Account"))),
                                                 "*", "SavedVariables", "RidersOfBrohan.lua"))
    reports = dedupe([r for f in files for r in load(f)])
    if not reports:
        print("No /rob wrong reports found.", file=sys.stderr)
        sys.exit(1)
    print(markdown(group(reports), args.min))


if __name__ == "__main__":
    main()
