"""One-time crawl of EverlookDB into the local cache (throttled < 5 req/s, resumable).

    uv run --directory mcp python ../tools/crawl_everlook.py [--faction alliance]

Fetches every quest record (giver / turn-in coords, objectives, drop sources) and every NPC
those quests need (spawn points). Re-running skips anything already cached.
"""
import argparse
import json
import sys
import time
import urllib.request

from wowguide_mcp import everlook

ap = argparse.ArgumentParser()
ap.add_argument("--faction", default="", help="alliance / horde: skip the other faction's quests")
a = ap.parse_args()

everlook.SAVE_EVERY = 50
req = urllib.request.Request(everlook.BASE + "/downloads/quests.json", headers={"User-Agent": everlook.UA})
rows = json.loads(urllib.request.urlopen(req, timeout=300).read())["data"]
skip = {"alliance": "horde", "horde": "alliance"}.get(a.faction.lower())
ids = [r["id"] for r in rows if not r.get("internal") and r.get("faction") != skip]
print(f"{len(ids)} quests to check", flush=True)
t0 = time.time()
for n, qid in enumerate(ids, 1):
    try:
        everlook.quest(qid, with_spawns=True)
    except Exception as e:  # noqa: BLE001
        print(f"quest {qid}: {e}", flush=True)
    if n % 200 == 0:
        everlook.flush()
        c = everlook._load()
        print(f"{n}/{len(ids)} quests, {len(c.get('npc', {}))} npcs, {(time.time()-t0)/60:.0f} min", flush=True)
everlook.flush()
c = everlook._load()
print(f"DONE: {len(c.get('quest', {}))} quests, {len(c.get('npc', {}))} npcs, {len(c.get('item', {}))} items", flush=True)
sys.exit(0)
