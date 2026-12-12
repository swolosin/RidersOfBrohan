# Architecture

Two addons, one MCP server, one data pipeline. The addon is the instant brain (reacts in game);
the AI is the deep brain (reasons on synced state, writes plans/settings the player applies).

```
RidersOfBrohan/        the guide (always on)               -> junctioned into the game's AddOns
  Core.lua            namespace, events (ns:On), saved vars, error capture, ns.Log (events for the AI)
  Data/               AI-written plan (Plan.lua), companion status, static tables;
                      Camping.lua and Professions.lua hold the facts the two coaches use (with sources)
  Modules/
    Map, State        position/zone maths; everything about the character (snapshot for the AI)
    QuestData         bridge to RidersOfBrohan_Data (loads it, caches Available/InLog/Completed)
    QuestLocations    where to go for a quest: our data first, Questie fallback  <- arrow uses this
    Focus             map modes (focus/nearby/all), gathering hotspots, extra-quest setting
    Pins, Tracker,    map pins, quest tracker, tooltips (replace Questie's UI)
    QuestTooltips
    Opportunity       Judge: do / skip / later / group for every quest (level, kind, travel, completionist);
                      quietly adds good on-route quests the plan missed; short detours
    Guide, Arrow      picks the next goal (AI plan > quest log > nearby quests) and points at it;
                      town batching (pick up same-camp quests before leaving), "next part returns here"
    Camp              camping coach (/rob camp): unlock, campfire tier, profession objects, rested XP
    Professions       profession coach (/rob prof): rank caps, training due, gathering behind level
    Gathering, Auction, Ranks, Bars, Automation   herb/ore, AH prices + form filling, spell ranks, bar layout, chores
    QuestieBridge     optional: reads Questie if installed, TomTom stand-in
    SelfTest, Commands
RidersOfBrohan_Data/      baked data, load-on-demand (generated - never hand-edit except API.lua)
  Meta, Quests, NPCs, Items, Services, Nodes, Recipes   <- tools/bake_db.py
  NPCLevels           mob level and rank <- bake_db.py (EverlookDB), tools/import_npc_levels.py (QuestieDB)
  API.lua             pure lookups (Eligible, Available, FindService, LevelingRecipes...) and the
                      routing core: MobLevel, LevelFit, Camps, ObjectiveSpots, BestSpot (the camp
                      that fits your level), QuestKind, WorkableAt, ReturnsHere, ZoneOverview,
                      CampingQuests
mcp/wowguide_mcp/   MCP server + companion app
  server.py           tools (list in INSTRUCTIONS); game.py SavedVariables + plan file;
  db.py               baked data via the addon's own API.lua;
  coach.py            the guide's camp and profession coaches (same Lua) for coach_advice;
  everlook.py/bnet.py online sources; companion.py background AI (auto-plan, /rob ask)
  local_ai.py         Ollama / llama.cpp / OpenAI-style servers: facts in, quest order out, our coordinates;
  web.py              the one HTTP helper for AI backends (standard library)
  wowpaths.py         the ONLY place that knows OS locations: Windows / macOS / Linux (Wine)
                      game folder detection, our data folder, remembered choice
ai/                 playbooks the AI reads (served as playbook_*.md by list_research)
tools/              install.py (any OS installer), migrate_names, crawlers, bake_db, import_npc_levels,
                    coverage_report (docs/QA/data-coverage.md), package, read_state
Install.* / Start Companion.* / *.sh   launchers: .cmd Windows, .command macOS, .sh Linux
tests/              run_all.py runs everything: luacheck, lint, guide/DB/MCP suites
.github/workflows/  ci.yml: run_all.py on Windows, macOS and Linux for every push and PR
docs/QA/            QA_PLAN.md (the cycle), IN_GAME_TEST_PLAN.md, results/, data-coverage.md
```

## How the arrow picks where to send you
1. `Guide.Pick` chooses the goal: the AI plan's step, else the quest log, else a nearby quest.
2. For a quest's objective, `QuestLocations.ObjectiveSpots` asks `DB.BestSpot`: every camp of every
   mob that counts (kill targets, any mob with a 4%+ drop chance, objects), each scored by distance
   x cost, where cost comes from `DB.LevelFit` (gray / easy / even / hard / deadly against your level),
   elites (x4), drop chance and camp size. The best spot wins; the note says the mob and its level.
   A mob with no level in the data (mostly Forever-only mobs) gets an estimate per camp,
   `DB.SpotLevel`: the median of the known mobs around that camp (`DB.AreaLevel`), unless that is
   more than 4 levels from the quest's level (Forever put new, higher quests in old zones), then the
   quest level. Estimated spots cost a little more and the note says "about level N".
3. `Opportunity.Judge` says whether a quest is worth doing now: `do`, `skip`, `later` (4+ levels
   above you) or `group` (dungeon, or elites below your level + 3). Completionist mode keeps short
   at-level quests in your area.
4. Before a long trip, `Guide.BatchPickup` looks for another quest from a giver near you whose work
   is at the same place (`DB.WorkableAt`), and points at that giver first.
5. At a turn-in, `DB.ReturnsHere` tells you when the next part sends you back where you were.
The companion and local AI use the same functions through db.py, so the AI and the arrow agree.

## Rules of thumb for new work
* **One source of truth.** Logic lives in Lua; the MCP server loads the same Lua (db.py)
  instead of re-implementing it. Data comes from bake_db.py, never hand-written coordinates.
* **New guide feature** = a module in `RidersOfBrohan/Modules`, TOC line, `/rob` command in Commands.lua,
  events via `ns.Log` (so the AI sees them), a pure function for the logic + a test in run_tests.py.
* **New AI ability** = an MCP tool in server.py (+ PLAN_TOOLS in companion.py if the background AI
  may use it) + a line in INSTRUCTIONS + the playbook that says when to use it + run_mcp_tests.py.
* **Every platform Blizzard ships on.** WoW Forever runs on Windows and macOS (Linux via Wine). Paths come
  from `wowpaths` only (lint rejects drive letters); file names in TOCs/Lua must match case exactly
  (lint checks); OS-specific behaviour (notifications, password store, screenshots) branches on
  `wowpaths.system()` and needs a fallback for the other two.
* **Forever first.** Check APIs against this client (ElvUI's code, Blizzard's) and data against
  Forever sources; Classic/retail memory is wrong often (e.g. Minor Healing Potion is First Aid).
* **Say what's unconfirmed.** Facts with no Forever source (profession ranks, some camp buffs) are
  marked UNCONFIRMED in code and docs, and the in-game test plan has a test that checks each one.
* Before committing: `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
  After a re-bake, also run `tools/coverage_report.py`.
