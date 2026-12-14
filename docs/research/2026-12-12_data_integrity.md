# Data integrity sweep and the copied chest spots (2026-12-12)

Sweep: `tools/integrity.py` (also run by `tests/run_db_tests.py`, which fails on anything its `KNOWN`
table doesn't list with a reason). Sources checked offline: the baked files, and QuestieDB's Forever
item/object/NPC/quest files and Classic quest file, fetched from GitHub raw (reachable). EverlookDB
itself was not reachable through the proxy, so nothing could be re-baked.

## 1. The 12 shared object coordinates (bake artefact)

Root cause, `tools/bake_db.py` `object_spots`: EverlookDB's item `node_spots` lists every object
whose loot holds the item, random-loot chests included. The bake took them in order, labelled every
point with the item's own name and kept the first 12. So every item a Battered Chest can hold
(Refreshing Spring Water, Silverleaf, Light Leather, Earthroot, Silver Bar, Shiny Red Apple) got the
same 12 chest spawns as "pick it up here" spots, and the same for Solid Chests (Healing Potion, Wool
Cloth...). The herb/ore map (`Nodes.lua`) had the same fault: every herb in a chest's loot got the
chest's spawns. Check: QuestieDB places those points on Battered/Horde/Alliance chest spawns; points
shifted by 7 map units hit a chest 1.9% of the time, the real ones about 50%.

Fix: `tools/import_questie_objects.py` writes `tools/data/item_objects.json` (object names; loot
containers = 12+ items in QuestieDB, or named like one). The bake names points after their object
and leaves containers out unless the item has no other source. `bake_db.py --repair` applied the
same rules to the baked files from QuestieDB's object spawns (idempotent, rewrites only changed
lines). Limits: it removes only points QuestieDB can place on a chest; points it can't place stay
(a few herb points in Orgrimmar, for example) until the next real bake.

| | Before | After |
|---|---|---|
| Items sharing an identical spot list under different names | 8 groups | 0 |
| Items with object spots / object points | 123 / 837 | 109 / 687 |
| Herb and ore points (`Nodes.lua`) | 10,262 | 5,593 |
| Quests with objectives but nowhere to send you (coverage report, Alliance) | 153 | 155 |

The 14 items that lost every object spot are world drops (cloth, leather, potions, Truesilver Bar);
their mob droppers stay. Ten crafting turn-ins (Thick Leather and Truesilver Bar: Sweet Amber, The
Great Silver Deceiver, Wild Leather Armor, the Thick Leather donations, Key Ingredients) now have no
objective spot: their only spots were chest spawns, which was wrong guidance, not coverage.

## 2. Integrity sweep: counts before and after

| Check | Before | After | What stays, and why |
|---|---|---|---|
| Quest giver NPC missing | 6 | 5 | Forever NPC ids with no record in EverlookDB or QuestieDB. Fixed: Stone Watcher of Norgannon (QuestieDB) |
| Quest turn-in NPC missing | 3 | 3 | Same Forever NPCs (217996, 218236) |
| Required level above quest level | 19 | 19 | 17 Classic quests where QuestieDB has the same pair (game data); 98025 (13/15) and 79365 have no second source |
| Required level above 60 | 1 | 1 | 79365 says 100, which hides it from everyone; no source for the right number (test D-INT-1) |
| Quest items with no record | 22 quests | 16 | Forever item ids nobody has. Fixed: 5 names from QuestieDB (Fine Thread, Hillman's Cloak, Pristine Hide of the Beast, two Logistics Task Briefings) |
| Prerequisite cycles / unknown prerequisites | 0 / 0 | 0 / 0 | |
| Duplicate ids in a file | 0 | 0 | |
| Coordinates outside 0-100 | 0 | 0 | quests, NPCs, items, services, nodes |
| Unknown map ids | 0 | 0 | 13 points sit on the continent maps (1414 Kalimdor, 1415 Eastern Kingdoms): valid positions, counted as information |
| Giver/turn-in spot on another continent than every spawn of that NPC | 1 | 1 | 94375 Call of Earth (dwarf shaman): spot in Dun Morogh, NPC id the Durotar one; the arrow uses the spot (test D-INT-4) |
| Next-quest links to unknown quests | 4 | 4 | harmless |

The NPC and item additions come from `tools/import_questie_drops.py` (now also quest NPCs and item
names, no date in the output). A zone-based continent check (quest zone vs. its spots) was tried and
dropped: it flags 199 quests, all real cross-continent chains (The Scythe of Elune: Ashenvale to
Duskwood).

## 3. New in Forever

Signal: QuestieDB's Classic Era quest list (`data/Classic/classicQuestDB.lua`) has 4,244 quests, the
highest id 9665, and its Forever list (`data/Forever/foreverQuestDB.lua`) has exactly the same ids.
The rest of our quests sit at 60860-66318 (25), 70000s (201), 80000s (742), 90000s (1,667) and
100000+ (5). So a quest of ours with an id above 9665 is not a
Classic Era quest. `tools/import_questie_quests.py` writes `nf = true` for those into
`QuestieQuests.lua` (deterministic; the file no longer carries a date). It refuses to tag if either
Questie list ever holds an id of 10000 or more, since the cut-off would stop meaning "not in Classic".

| | Quests |
|---|---|
| ours | 6,872 |
| tagged new in Forever (id > 9665) | 2,640 |
| ids <= 9665 that Questie doesn't list (not tagged) | 49 |

Caveats:
* The 25 ids in 60860-66318 (warlock summoning, Book of Deathstones and the like) are retail-era ids
  that Classic Era doesn't have; they are tagged because Questie's Classic list doesn't have them. Some
  may be old content that Forever re-added rather than new content (UNCONFIRMED).
* The 49 low ids without Questie data are old Classic ids (removed or unused quests); they stay untagged.
* "Changed in Forever" (a Classic quest with new levels, rewards or objectives) has no reliable offline
  signal: EverlookDB is unreachable (proxy 403, no cache), and the 2026-12-12 spot check found Questie's
  levels equal to ours on every Classic quest. Not tagged.

Exposed as `DB.NewInForever(q)`, `new_in_forever` in MCP quest_details and lookup's quest brief, and
"(new in Forever)" on the quest tooltip line (test D-INT-5).

