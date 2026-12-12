# Data sources & confidence

Read on 2026-12-04.

| Data | Source | Confidence |
|---|---|---|
| Zone level bands, route order 1-60, dungeon levels | conquestcapped.com/guides/wow-forever/wow-forever-leveling/ | Medium — the page's step-by-step route is an interactive tool; zone-level bands only. 31-60 based on the guide, not personally verified. |
| Recommended minimum zone levels | warcrafttavern.com/forever/guides/leveling/ | Good |
| Dungeon list / names | warcrafttavern.com Forever dungeon nav | Good (names), levels from ConquestCapped |
| Hub coordinates | Classic-era positions (Goldshire, Sentinel Hill, ...) | **Unverified for Forever** — only a fallback; Questie NPC data wins when available |
| Herb / ore skill levels and gathering zones | Classic values | Good for classic zones; Forever's new zones not mapped |
| Forever mechanics | ConquestCapped summary: classic XP curve (4,084,700 to 60); dungeon mob XP 60% of Classic (later raised 50% by hotfix?); no dungeon finder; 5 instances/hour; quests not shareable in dungeons; rested doubles kill XP | Medium |

| Mob levels (NPCLevels.lua) | QuestieDB `foreverNpcDB` levels (Classic-derived); `tools/bake_db.py` prefers EverlookDB's game-client levels when it can reach them | Good for Classic mobs; Forever-only mobs and changed levels need a bake from EverlookDB. Coverage: `docs/QA/data-coverage.md` (about 75% of placed objectives know every mob level; the rest, mostly Forever-only mobs, are estimated per camp from the known mobs around it or from the quest level, shown as "about level N") |
| Camping (The Great Outdoors, campfire tiers, objects, buffs, Camp Tent rested top-up) | Blizzard news 24301516 (read 2026-12-12), warcrafttavern Forever camping guide | Good for the system; exact buff values and object recipes UNCONFIRMED. No source mentions a "campfire reputation", so the addon has none |
| Profession ranks and level gates | Icy Veins, "WoW Forever professions overview" (checked 2026-12-12): crafting Journeyman 10/50, Expert 20/125, Artisan 35/200 (same as Classic); gathering Expert at level 10, Artisan at 25 (a Forever change). Warcraft Tavern's trainer guide: Cooking, Fishing, First Aid Expert from books, Artisan from quests; gathering trainers outside starting areas teach every rank | One community source for the levels: UNCONFIRMED — in-game tests P1-P9 in `docs/QA/IN_GAME_TEST_PLAN.md` |
| Class milestones | Classic class-quest levels matched to quest names in the baked data; checked against conquestcapped's "WoW Forever Class Quests Guide" and Warcraft Tavern's "Druid Cat Form Quests Guide" (2026-12-12) | Levels from two community guides; Forever-only rewards marked; in-game tests K1-K7 |
| Quest prerequisites (any one of, pick one) | QuestieDB Forever quest DB (`QuestieQuests.lua`); taken only where name and giver match ours | Good for classic quests; Questie has some Alliance/Horde copies swapped, those are skipped (see `docs/QA/spot-check-2026-12-12.md`) |
| Forever follow-up links and Camping 101 | outof.games Forever DB, game data 1.60.1, read 2026-12-12 (`Fixes.lua`) | Good source, few quests checked; UNCONFIRMED in game, tests D1-D4 |
| Spot-check reference | 34 quests from outof.games (`docs/QA/spot-check-reference.txt`), rerun with `tools/spot_check.py` | 0 mismatches on 2026-12-12 |
| Skinning skill per mob level | Classic formula: (level−10)×10 up to level 20, level×5 above | Classic-good, UNCONFIRMED for Forever |

Research notes for these: `docs/research/2026-12-12_forever_camping_and_leveling.md`, `docs/research/2026-12-12_forever_spot_check_and_hotfixes.md`.

The full data check of 2026-12-12 (method, sample, results, what's left to review): `docs/QA/spot-check-2026-12-12.md`.

Could not read (HTTP 403): overgear.com Forever 1-60 guide, icy-veins Forever leveling news.

## To improve next
* Verify hub coordinates in game (`/rob way` + report back) and fix `Data/Zones.lua`.
* Hubs + gathering data for Zephras Isle, Riverglades, Shen'dralas, Mount Hyjal.
* Dungeon entrance coordinates for the new Forever dungeons.
* Run `tools/bake_db.py` where EverlookDB is reachable, then `tools/coverage_report.py`, to raise mob-level coverage.
* Confirm the camping and profession facts marked UNCONFIRMED with the in-game test plan.
