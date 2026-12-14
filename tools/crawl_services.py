"""Fetch locations of every service NPC (trainers, vendors, flight masters, innkeepers, bankers...)
into the EverlookDB cache. Throttled and resumable like crawl_everlook.py.

    uv run --directory mcp python ../tools/crawl_services.py
"""
import json
import sys
import time

from wowguide_mcp import everlook

everlook.SAVE_EVERY = 50
from wowguide_mcp import wowpaths

rows = json.loads((wowpaths.data_dir() / "npcs_bulk.json").read_text(encoding="utf-8"))["data"]
want = [r["id"] for r in rows if not r.get("internal")
        and {x.strip() for x in str(r.get("services") or "").split(",")} - {"", "quests"}]
print(f"{len(want)} service NPCs", flush=True)
t0 = time.time()
for n, nid in enumerate(want, 1):
    try:
        everlook.npc(nid)
    except Exception as e:  # noqa: BLE001
        print(f"npc {nid}: {e}", flush=True)
    if n % 200 == 0:
        everlook.flush()
        print(f"{n}/{len(want)} npcs, {(time.time()-t0)/60:.0f} min", flush=True)
everlook.flush()
print("DONE", flush=True)
sys.exit(0)
