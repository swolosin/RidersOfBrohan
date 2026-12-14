# Performance audit (2026-12-12)

Why: players uninstall addons that drop frames, lengthen loading screens or grow huge SavedVariables.
This note lists every timer, OnUpdate and busy event handler in `RidersOfBrohan/`, what each costs,
what changed, and the numbers before and after. In-game checks: `docs/QA/IN_GAME_TEST_PLAN.md`, 7g.

## How it was measured

Outside the game, with the test stub (`tests/wow_stub.lua`) and the real baked data
(`RidersOfBrohan_Data`), in lupa's Lua 5.1: a level 12 character in Westfall with 20 Westfall quests
(level 10-16, kill or collect) in the log, no AI plan. Allocation was read with
`collectgarbage("count")` while the collector was stopped. The stub allocates on every frame method
and vector it returns, which the real client doesn't, so absolute numbers are only for comparing
before and after. The script is a throwaway (not committed); the regression tests are in
`tests/run_tests.py` (`perf_data_tests`, `perf_tests`).

## Before / after

| What | Before | After |
|---|---|---|
| `Guide:Recompute`, 20 quests, steady state | 3.2 ms, 1.33 MB allocated, 20 `DB.BestSpot` calls | 0.4 ms (first pick after a change ~3 ms), 66 KB, 0 `DB.BestSpot` calls |
| `State.Quests()` reads per pick (with an AI plan) | 3-5 (plan status, plan step, detours, pick) | 1 (`State.Pass`) |
| Periodic recompute (2 s ticker) | every 4 s, always, also in combat and with the guide off | every 4 s only while you move (10+ yards); standing still once every 30 s; never in combat or with the guide off |
| One `ns.Safe` call (every timer and guarded script) | ~290 B (a closure and an argument table) | 0 B |
| One `QUEST_LOG_UPDATE` dispatch (6 handlers) | ~1.6 KB | ~2 B |
| 200 x (`QUEST_LOG_UPDATE` + `BAG_UPDATE_DELAYED` + `UNIT_QUEST_LOG_CHANGED`), then timers | 1 recompute, 20 `DB.BestSpot`, 1 snapshot after 3 s | 1 recompute, 0 `DB.BestSpot` (cached), 1 snapshot after 15 s and never in combat |
| Arrow frame (33 per second, walking) | ~2.2 KB per frame in the stub | ~1.4 KB in the stub; the rest is the stub's own frame methods and vectors |
| `/rob perf` | none | off by default; while off `ns.Safe` is the plain function (no wrapper, no clock read) |

## Every periodic and busy handler

| Where | How often | Cost before | Change |
|---|---|---|---|
| `Core` event bus (`ns:Fire`) | every event | `ns.Safe` per handler: a closure plus a table each | arguments go through one reused table (re-entrant: copied to the stack before the handler runs); a closure only past 10 arguments |
| `Arrow` OnUpdate | 33/s while the arrow shows (hidden frames get no OnUpdate) | `ns.Safe` closure; `Map.FromPlayer` builds ~5 vectors; a new distance string every frame | allocation-free `ns.Safe`; `Map.FromPlayer` reuses the player's world position while the map position is the same and the last target's world position (exact matches only); the distance line is formatted only when the shown yard or compass point changes |
| `Guide` 2 s ticker | 0.5/s | full pick every 4 s: every quest's `DB.BestSpot`, quest log read several times; in combat too | `Guide.Tick`: rests when the guide is off, in combat (`PLAYER_REGEN_ENABLED` catches up) and while you stand still (10 yards, 30 s); one quest log read per pick (`State.Pass`) |
| `Guide` quest/zone/level events | `QUEST_LOG_UPDATE` storms (dozens per second while looting) | already debounced (0.5 s) | unchanged; cheaper picks thanks to the spot cache |
| `QuestLocations.NearestForQuest` / `ObjectiveSpots` | per quest per pick, plus detours and batching | `DB.BestSpot` rates every camp of every mob, ~65 KB per quest | per-quest cache, kept until the quest data changes (`CG_QUESTDATA_CHANGED`: accept, turn-in, level up), its objectives' done state, your level, the `/rob wrong` list, or you move 40 yards; hands out copies (callers set kind/key/note on them) |
| `Opportunity.Context` | per nearby available quest per pick (up to 80), per giver in `O.Find` every 4 s | `DB.BestSpot(q, who)` with no position each time | kept per quest until your level or the quest data changes |
| `Guide` 30 s ticker (bag space) | 1/30 s | cheap | unchanged |
| `State` snapshot | every 120 s, plus 3 s after any bag or money change | reads spells, talents, bags, bars: the heaviest read in the addon, and it ran every few seconds while looting in combat | bag/money changes wait 15 s and never run in combat (they run when combat ends); the 120 s ticker and `/rob sync` unchanged |
| `Logistics` flights / travel OnUpdate | every 5 s | throttled; flight masters list cached | unchanged |
| `Opportunity` extras OnUpdate | every 4 s | throttled, skips in combat / guide off | unchanged (cheaper through the Context cache) |
| `Crowded` OnUpdate | every 5 s | throttled, skips in combat / guide off; one `GetQuestObjectives` | unchanged |
| `Pins` on `QUEST_LOG_UPDATE` / `BAG_UPDATE_DELAYED` | every event | only clears a flag; progress read once per frame | unchanged |
| `Pins.Refresh` on `CG_QUESTDATA_CHANGED` | accept, turn-in, level up | only while the world map is open | unchanged |
| `Tracker` / `Panel` render | quest, bag, zone events | debounced 0.3 / 0.4 s; the panel is shown by default (~0.1 ms per render in the stub) | unchanged |
| `Narrator` done check | `QUEST_LOG_UPDATE` | debounced 1 s | unchanged |
| `Ranks` | spell events | debounced 1 s, waits for combat to end | unchanged |
| `UNIT_AURA`, `COMBAT_LOG_EVENT_UNFILTERED`, `PLAYER_STARTED_MOVING` | | not registered by any module | none needed |

## Loading

`RidersOfBrohan_Data` (about 3.6 MB of Lua, mostly Quests, NPCs and Recipes) is load-on-demand and
loads at login (`PLAYER_LOGIN`), while the loading screen still shows; its indexes (`campCache`, the
area grid, item uses) build lazily on first use. Loading it later would turn a hidden cost into a
visible hitch, so it stays. `QD.loadMs` now records how long `LoadAddOn` took (two clock reads, once)
and `/rob perf` prints it (PF1). The data files are another agent's area this cycle; splitting
`Recipes.lua` into its own load-on-demand addon (only needed with a profession window open) is the
next step if PF1 shows the load is long.

## SavedVariables

| Table | Before | Now | Read by |
|---|---|---|---|
| `char.log` | 200 rows | 200 rows (`ns.LOG_MAX`), trimmed at login too | game.py / read_state.py: last 40 |
| `char.errors` | no cap (distinct messages with numbers in them each add a row) | 50, oldest `last` first (`ns.ERRORS_MAX`); also at login | game.py / read_state.py: all values |
| `char.skipped` | every `/rob skip` kept forever | expired entries dropped at login (`ns.PruneSkipped`) | the guide only |
| `char.journal` | 400 quests, 1200 characters per text field (worst case ~2 MB) | 400 quests; past the newest 150, handed-in quests keep 300 characters of quest and completion text and drop the progress text (`Narrator.Trim`, at login) | game.py journal, `quest_story`, `quest_history` (fields unchanged; `read_in_game` still true) |
| `db.nodes[kind][map]` (account-wide) | no cap | 300 per map, the least-gathered then oldest drop (`Gathering.PruneNodes`, on record and at login) | read_state.py: counts per map |
| `db.wrongSpots` | 200 | unchanged | game.py, read_state.py |
| `char.snapshot`, `selftest`, `training`, `recipes`, `flights`, `extraQuests`, `oppSkip`, `classQuestsSeen` | one each, or bounded by the game's quests, recipes or flight masters | unchanged | |

## Profiler (`/rob perf`)

- `/rob perf on` swaps `ns.Safe` and `ns.Safe1` for timed versions and makes `ns:Fire` time each
  handler; `/rob perf off` puts the plain functions back (a test checks they are the same functions).
  Session only: `/reload` turns it off, so a forgotten `on` costs nothing next session.
- Times come from `debugprofilestop()` differences (it is in `tests/data/forever_api.txt`).
  `debugprofilestart` is never called, because other addons share that clock.
- Keys: the `where` label of `ns.Safe` / `ns.OnTick` / `ns.Guard` (`tick`, `recompute`, `arrow`, ...),
  and `EVENT (Module)` for event handlers. The module name comes from `debugstack` once, when the
  handler registers; the report rolls `EVENT (Module)` rows up per module.
- Times are inclusive: a handler that fires another event counts that event's time too.
- `/rob selftest` adds a one-line `profiler` summary while it's on; `/rob perf` also prints the data
  addon's load time.

## UNCONFIRMED (needs the game, section 7g)

- The exact `debugstack` line format on Forever. The parser takes any `Name.lua` that isn't Core, so
  both `Interface/AddOns/...` and `[string "@Interface/AddOns/..."]` forms work; when it finds none,
  rows show the bare event name.
- That a camp choice cached until you move 40 yards never sends you somewhere visibly worse (the arrow's
  distance and arrival are always live; only the choice between camps can lag by up to 40 yards).
- Real-client numbers: framerate, memory and the data addon's load time (PF1-PF7).
