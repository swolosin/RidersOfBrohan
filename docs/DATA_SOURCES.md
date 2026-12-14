# Data sources & confidence

Read on 2026-12-04.

| Data | Source | Confidence |
|---|---|---|
| Zone level bands, route order 1-60, dungeon levels | conquestcapped.com/guides/wow-forever/wow-forever-leveling/ | Medium — the page's step-by-step route is an interactive tool; zone-level bands only. 31-60 based on the guide, not personally verified. |
| Recommended minimum zone levels | warcrafttavern.com/forever/guides/leveling/ (re-read 2026-12-12: Riverglades 35, Shen'dralas 40, Mount Hyjal 60); Icy Veins zones-and-maps (21 Sep 2026) | Good. Exception: Mount Hyjal kept at 55 because the baked game data opens its quests at 54-57 (quest levels 56-60); see `Data/Zones.lua` |
| Dungeon list, level ranges, locations | warcrafttavern.com/forever/guides/dungeons/ (read 2026-12-12; follows the in-game Looking For Group tool, differs from Blizzard's September numbers). `best` ranges are ours, from ConquestCapped | Good (names, ranges, zones); entrance coordinates not verified |
| Hub coordinates | Classic-era positions (Goldshire, Sentinel Hill, ...) | **Unverified for Forever** — only a fallback; Questie NPC data wins when available |
| Herb / ore skill levels and gathering zones | Classic values | Good for classic zones; Forever's new zones not mapped |
| Forever mechanics | ConquestCapped summary: classic XP curve (4,084,700 to 60); 5 instances/hour; quests not shareable in dungeons; rested doubles kill XP. Dungeon kill XP +50% (Blizzard hotfix Nov 9; dungeon quests' extra XP halved in the Oct 1 beta notes, unchanged since); party XP cancelled only when a member is more than 12 levels above the mob (Kaivax, Nov 14, via Warcraft Tavern 15 Nov). Classic Looking For Group listing tool, no queue, no teleport, meeting stones don't summon (Warcraft Tavern, 14 Sep 2026) | Medium; hotfix lines Good |

| Mob levels (NPCLevels.lua) | QuestieDB `foreverNpcDB` levels (Classic-derived); `tools/bake_db.py` prefers EverlookDB's game-client levels when it can reach them | Good for Classic mobs; Forever-only mobs and changed levels need a bake from EverlookDB. Coverage: `docs/QA/data-coverage.md` (about 75% of placed objectives know every mob level; the rest, mostly Forever-only mobs, are estimated per camp from the known mobs around it or from the quest level, shown as "about level N") |
| Camping (The Great Outdoors, campfire tiers, objects, buffs, Camp Tent rested top-up) | Blizzard news 24301516 (read 2026-12-12), warcrafttavern Forever camping guide | Good for the system; exact buff values and object recipes UNCONFIRMED. No source mentions a "campfire reputation", so the addon has none |
| Profession ranks and level gates | Icy Veins, "WoW Forever professions overview" (checked 2026-12-12): crafting Journeyman 10/50, Expert 20/125, Artisan 35/200 (same as Classic); gathering Expert at level 10, Artisan at 25 (a Forever change). Warcraft Tavern's trainer guide: Cooking, Fishing, First Aid Expert from books, Artisan from quests; gathering trainers outside starting areas teach every rank | One community source for the levels: UNCONFIRMED — in-game tests P1-P9 in `docs/QA/IN_GAME_TEST_PLAN.md` |
| Riding | Warcraft Tavern riding guide (read 2026-12-12): Apprentice at 40, 100 g training, first mount free from the racial "Learning to Ride" quest; Journeyman at 60, 1000 g, swift mount 200 g; Honored with your faction takes 10% off both. Paladins and Warlocks get riding with their class mount (Blizzard hotfixes Nov 9, Dec 8) | Good for the costs; UNCONFIRMED in game |
| Class milestones | Classic class-quest levels matched to quest names in the baked data; checked against conquestcapped's "WoW Forever Class Quests Guide" and Warcraft Tavern's "Druid Cat Form Quests Guide" (2026-12-12) | Levels from two community guides; Forever-only rewards marked; in-game tests K1-K7 |
| Quest prerequisites (any one of, pick one) | QuestieDB Forever quest DB (`QuestieQuests.lua`); taken only where name and giver match ours | Good for classic quests; Questie has some Alliance/Horde copies swapped, those are skipped (see `docs/QA/spot-check-2026-12-12.md`) |
| Forever follow-up links and Camping 101 | outof.games Forever DB, game data 1.60.1, read 2026-12-12 (`Fixes.lua`) | Good source, few quests checked; UNCONFIRMED in game, tests D1-D4 |
| Spot-check reference | 34 quests from outof.games (`docs/QA/spot-check-reference.txt`), rerun with `tools/spot_check.py` | 0 mismatches on 2026-12-12 |
| Skinning skill per mob level | Classic formula: (level−10)×10 up to level 20, level×5 above | Classic-good, UNCONFIRMED for Forever |

Research notes for these: `docs/research/2026-12-12_forever_camping_and_leveling.md`, `docs/research/2026-12-12_forever_spot_check_and_hotfixes.md`.

The full data check of 2026-12-12 (method, sample, results, what's left to review): `docs/QA/spot-check-2026-12-12.md`.

Could not read (HTTP 403): overgear.com Forever 1-60 guide, icy-veins Forever leveling news.

## Player reports (/rob wrong)
When the arrow points at a spot that's wrong for Forever, players type `/rob wrong [note]`. Reports
are kept per account in `WTF/Account/<account>/SavedVariables/RidersOfBrohan.lua`
(`RidersOfBrohanDB.wrongSpots`): quest, kind (giver / turnin / objective / plan), map, x, y, the map's
size in yards, NPC id, note, date, addon version, the player's level and faction and how far they
stood from the spot. No character name. The arrow and the AI already avoid those spots for that
player; a data fix helps everyone. To turn reports into fixes (no network needed):

1. Collect the account files (players can send theirs; `read_state.py` JSON works too).
2. `uv run --directory mcp python ../tools/wrong_spots_report.py <files...>` merges reports of the
   same quest and kind within 40 yards and prints a checklist: our data's spot for that quest, the
   reports (date, version, level, faction, distance, note), "strong" when two or more players stood
   at the spot, and the likely fix.
3. Check each one against a Forever source (`search_forever_db`, EverlookDB, Wowhead's Forever page and
   its comments, or in game). A single report, or one from far away, is a lead, not a fact.
4. Giver or turn-in in the wrong place: `Fix(<id>, "sl" | "el", { map, x, y })` in
   `RidersOfBrohan_Data/Fixes.lua`, with the source and date, UNCONFIRMED, plus a row in the in-game
   test plan. Hidden by a prerequisite: fix `pre` / `preAny` the same way. A mob or drop that isn't
   there is a bake or upstream problem: note it under `docs/QA/results/` and tell the source.
5. Don't commit the reports, their notes (players' own words) or account names.

## To improve next
* Verify hub coordinates in game (`/rob way` + report back) and fix `Data/Zones.lua`.
* Hubs + gathering data for Zephras Isle, Riverglades, Shen'dralas, Mount Hyjal.
* Dungeon entrance coordinates for the new Forever dungeons (their zones are now known: `Data/Dungeons.lua`).
* Run `tools/bake_db.py` where EverlookDB is reachable, then `tools/coverage_report.py`, to raise mob-level coverage.
* Confirm the camping and profession facts marked UNCONFIRMED with the in-game test plan.
