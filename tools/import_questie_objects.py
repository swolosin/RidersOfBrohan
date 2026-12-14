"""Which game objects hold which items (writes tools/data/item_objects.json for tools/bake_db.py).

    python tools/import_questie_objects.py <QuestieDB>/data/Forever/foreverItemDB.lua <QuestieDB>/data/Forever/foreverObjectDB.lua

Why: EverlookDB's item records list node_spots {objectID: [[map,x,y]..]} for every object whose loot
holds the item, random-loot chests included. A Battered Chest holds Refreshing Spring Water, Silverleaf,
Light Leather, Silver Bar... so the bake gave all of them the chest's first 12 spawns as "pick it up
here" spots, each labelled with the item's own name (the 12-identical-coordinates artefact, found
2026-12-12). This table tells the bake which objects are such loot containers and what every object
is called, so object spots carry the object's name and skip chests when the item has another source.

Container rule: an object whose loot holds CONTAINER_MIN_ITEMS or more distinct items in QuestieDB,
and every object with the same name as one (Questie only lists quest-relevant items, so counts run
low: one Battered Chest id shows 5 items, another 18). On 2026-12-12 the largest ore veins held 10
(Small Thorium Vein), quest crates 1-3, Battered/Tattered Chests 18 and Solid Chests hundreds.
Each row is id: [name, items, 1 if container].

Source: QuestieDB (https://github.com/Questie/QuestieDB, GPL-3.0), item objectDrops and object names
and spawns. Read as text (regex), never executed. Output is sorted and has no date: same input, same file.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_questie_drops import LINE, PAIR, ZONE, fields, unquote  # noqa: E402

OUT = ROOT / "tools" / "data" / "item_objects.json"
CONTAINER_MIN_ITEMS = 12


def parse_object_drops(item_text: str) -> dict[int, list[int]]:
    """item -> object ids whose loot holds it (QuestieDB itemKeys.objectDrops, field 3)."""
    out = {}
    for m in LINE.finditer(item_text):
        f = fields(m.group(2))
        if len(f) > 2 and f[2] not in ("nil", ""):
            ids = [int(x) for x in f[2].strip("{}").split(",") if x.strip().isdigit()]
            if ids:
                out[int(m.group(1))] = ids
    return out


def parse_objects(object_text: str) -> dict[int, tuple[str, list[tuple[int, float, float]]]]:
    """object -> (name, spawns as (AreaTable zone id, x, y))."""
    out = {}
    for m in LINE.finditer(object_text):
        f = fields(m.group(2))
        if not f or f[0] == "nil":
            continue
        sp = []
        if len(f) > 3 and f[3] != "nil":
            for z in ZONE.finditer(f[3]):
                sp += [(int(z.group(1)), float(x), float(y)) for x, y in PAIR.findall(z.group(2))]
        out[int(m.group(1))] = (unquote(f[0]), sp)
    return out


def item_counts(drops: dict[int, list[int]]) -> dict[int, int]:
    counts: dict[int, int] = {}
    for objs in drops.values():
        for o in set(objs):
            counts[o] = counts.get(o, 0) + 1
    return counts


def containers(drops: dict[int, list[int]], names: dict[int, str] | None = None) -> set[int]:
    """Loot containers: CONTAINER_MIN_ITEMS+ items, plus objects named like one (with names)."""
    counts = item_counts(drops)
    out = {o for o, c in counts.items() if c >= CONTAINER_MIN_ITEMS}
    if names:
        chest_names = {names[o] for o in out if names.get(o)}
        out |= {o for o in counts if names.get(o) in chest_names}
    return out


def build(item_text: str, object_text: str) -> dict:
    drops = parse_object_drops(item_text)
    objs = parse_objects(object_text)
    counts = item_counts(drops)
    chests = containers(drops, {o: v[0] for o, v in objs.items()})
    table = {str(o): [objs[o][0] if o in objs else None, counts[o], 1 if o in chests else 0] for o in sorted(counts)}
    return {"source": "QuestieDB data/Forever foreverItemDB.lua objectDrops + foreverObjectDB.lua names (GPL-3.0)",
            "container_min_items": CONTAINER_MIN_ITEMS,
            "objects": table}


def render(data: dict) -> str:
    """One object per line, in id order, so a re-import diffs cleanly."""
    rows = [f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in data["objects"].items()]
    return ("{\n" + f'"source": {json.dumps(data["source"])},\n"container_min_items": {data["container_min_items"]},\n'
            + '"objects": {\n' + ",\n".join(rows) + "\n}}\n")


def load(path: Path = OUT) -> tuple[dict[int, str], set[int]]:
    """(object id -> name, loot container ids) from the committed table; empty when it's missing."""
    if not path.exists():
        return {}, set()
    j = json.loads(path.read_text(encoding="utf-8"))
    names = {int(k): v[0] for k, v in j["objects"].items() if v[0]}
    return names, {int(k) for k, v in j["objects"].items() if v[2]}


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    data = build(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"),
                 Path(sys.argv[2]).read_text(encoding="utf-8", errors="replace"))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(data), encoding="utf-8", newline="\n")
    n = sum(1 for v in data["objects"].values() if v[2])
    print(f"{len(data['objects'])} objects, {n} loot containers. Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
