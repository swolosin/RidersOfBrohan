"""Quest stacking and pacing: do everything in one place in one go, and nothing above the player's level.

problems() - what a plan gets wrong: second trips that one would do, quests too high at that point
tidy()     - the same fixes applied by code, for plans a small local model put in order
Distances are map percent: precise enough inside one zone, and zones are never compared."""
from . import db

HUB = 6.0       # stops this close are the same town or camp
AREA = 8.0      # objectives this close are one trip
OVER = 3        # quest levels above the player that are still fair alone (Opportunity.LATER - 1)


def _ids(v) -> list[int]:
    return [int(i) for i in (v if isinstance(v, list) else [v] if v else [])]


def used(steps: list[dict]) -> set[int]:
    return {i for s in steps for k in ("pickup", "done", "turnin") for i in _ids(s.get(k))}


def _near(a: dict | None, b: dict | None, r: float) -> bool:
    if not a or not b or a.get("zone") != b.get("zone") or None in (a.get("x"), a.get("y"), b.get("x"), b.get("y")):
        return False
    return ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 <= r


def _run_end(steps: list[dict], i: int, r: float) -> int:
    """Index just past the unbroken run of stops around steps[i]."""
    j = i + 1
    while j < len(steps) and _near(steps[i], steps[j], r):
        j += 1
    return j


def tidy(steps: list[dict]) -> list[dict]:
    """Pickups move to the first visit of their town, objectives next to others in the same area (once the
    quest is in hand). Only for quests that can all be picked up right now. One quest per step. Pure, tested."""
    out: list[dict] = []
    for w in steps:
        at = None
        if w.get("pickup"):
            at = next((_run_end(out, j, HUB) for j, o in enumerate(out) if _near(o, w, HUB)), None)
        elif w.get("done"):
            got = next((j for j, o in enumerate(out) if w["done"] in _ids(o.get("pickup"))), -1)
            at = next((_run_end(out, j, AREA) for j, o in enumerate(out)
                       if j > got and o.get("done") and _near(o, w, AREA)), None)
        out.insert(len(out) if at is None else at, w)
    return out


def problems(steps: list[dict], w: dict) -> list[str]:
    """Plain warnings about a plan for this character. Levels count quest XP only, so they run a little low."""
    out: list[str] = []
    level, xp, need = w["level"], w.get("xp") or 0, w.get("xpMax") or 0
    levels: list[int] = []          # level on arrival at each step
    turned_at: dict[int, int] = {}
    picked_at: dict[int, int] = {}
    high: set[int] = set()
    for i, s in enumerate(steps):
        levels.append(level)
        for q in filter(None, map(db.quest_summary, _ids(s.get("pickup")) + _ids(s.get("done")))):
            if q["id"] in high or q["dungeon"]:
                continue
            lvl = f"about level {level} by then (quest XP only)" if level > w["level"] else f"level {level}"
            if s.get("pickup") and (q["min_level"] or 0) > level:
                high.add(q["id"])
                out.append(f"- step {i + 1}: {q['id']} {q['name']!r} can't be picked up before level {q['min_level']}; the player is {lvl}.")
            elif (q["level"] or 0) > level + OVER:
                high.add(q["id"])
                out.append(f"- step {i + 1}: {q['id']} {q['name']!r} is level {q['level']}; the player is {lvl}. "
                           "Too hard alone: move it later or leave it for the next plan.")
        for q in _ids(s.get("pickup")):
            picked_at.setdefault(q, i)
        for q in _ids(s.get("turnin")):
            turned_at.setdefault(q, i)
            if need:
                xp += (db.quest_summary(q) or {}).get("xp") or 0
                while xp >= need:
                    xp, level, need = xp - need, level + 1, need * 1.08     # each level needs a bit more
    for i, s in enumerate(steps):
        if s.get("pickup"):
            j = next((j for j in range(i) if _near(steps[j], s, HUB)), None)
            end = _run_end(steps, j, HUB) if j is not None else i
            if end >= i:
                continue
            for q in filter(None, map(db.quest_summary, _ids(s["pickup"]))):
                unlocked = any(end <= turned_at.get(int(p), -1) <= i for p in q["previous"] or [])
                early = (q["min_level"] or 0) > levels[j] or (q["level"] or 0) > levels[j] + OVER
                if not unlocked and not early:
                    out.append(f"- step {i + 1}: pick up {q['id']} {q['name']!r} at step {j + 1} already, the plan is in that town then.")
        elif s.get("done"):
            qid = int(s["done"])
            j = next((j for j in range(i) if steps[j].get("done") and int(steps[j]["done"]) != qid
                      and picked_at.get(qid, -1) < j and _near(steps[j], s, AREA)), None)
            if j is not None and _run_end(steps, j, AREA) < i and (_level(qid) <= levels[j] + OVER):
                out.append(f"- step {i + 1}: {qid} is in the same area as step {j + 1} and already in the log: do both in one trip.")
    return out


def _level(qid: int) -> int:
    return (db.quest_summary(qid) or {}).get("level") or 0
