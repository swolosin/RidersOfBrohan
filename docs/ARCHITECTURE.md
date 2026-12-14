# Architecture

Two addons, one MCP server, one data pipeline. The addon is the instant brain (reacts in game);
the AI is the deep brain (reasons on synced state, writes plans/settings the player applies).

```
RidersOfBrohan/        the guide (always on)               -> junctioned into the game's AddOns
  Core.lua            namespace, events (ns:On), saved vars, error capture, ns.Log (events for the AI),
                      SavedVariables caps (ns.Prune), the /rob perf profiler (ns.Perf, off by default)
  Data/               AI-written plan (Plan.lua), companion status (Companion.lua), their blanks (Defaults.lua);
                      static tables: Zones.lua, ZoneIDs.lua, Routes.lua, Dungeons.lua, Gathering.lua;
                      Camping.lua, Professions.lua, ClassMilestones.lua: the facts the coaches use (with sources);
                      Lore.lua (zone and town lore, our own words), Upgrades.lua (wands, free bag and gear upgrades)
  Modules/
    Map, State        position/zone maths; everything about the character (snapshot for the AI)
    QuestData         bridge to RidersOfBrohan_Data (loads it, caches Available/InLog/Completed)
    QuestLocations    where to go for a quest: our data first, Questie fallback  <- arrow uses this
    WrongSpots        /rob wrong: the player marks the arrow's spot wrong (RidersOfBrohanDB.wrongSpots,
                      account-wide); QuestLocations leaves it out (same quest + kind within 40 yards)
    Focus             map modes (focus/nearby/all), gathering hotspots, extra-quest setting
    Pins, Tracker,    map pins, quest tracker, tooltips (replace Questie's UI)
    QuestTooltips
    Opportunity       Judge: do / skip / later / group for every quest (level, kind, travel, completionist);
                      quietly adds good on-route quests the plan missed; short detours
    Guide, Arrow      picks the next goal (AI plan > quest log > nearby quests) and points at it;
                      town batching (pick up same-camp quests before leaving), "next part returns here"
    Logistics         quest log space (/rob log: what to drop, never abandons; Opportunity stops adding extras
                      to a nearly full log), flight paths learned from the flight map + "you don't have
                      this one" when you pass a flight master (/rob flights), hearthstone (inn spot, cooldown);
                      travel planner L.Travel (/rob travel, one tip for a far target), loaded by mcp travel.py
    Camp              camping coach (/rob camp): unlock, campfire tier, profession objects, rested XP
    Professions       profession coach (/rob prof): rank caps, training due, gathering behind level
    ClassCoach        class coach (/rob class): pet, totem, stance and form quests, class pacing notes
    Trainer           training budget (/rob train): reads the class trainer list you open (never buys) into
                      ns.char.training; cost now / next two levels, level-up and auction house reminders,
                      riding goal (Data/Upgrades.lua; Riding read by skill line ID, marked unknown when unreadable),
                      a class trainer ("nearest" only with a real distance, else your continent first);
                      an empty list after a visit means all bought; levels the list couldn't show are estimated;
                      coach.py loads the same file
    Party             party coach (/rob party, once per session on GROUP_ROSTER_UPDATE): shared kills vs
                      per-player quest drops, level gaps and dungeon XP; State.Party snapshots size, raid
                      flag and each member's level and class (no names)
    Gathering, Auction, Ranks, Bars, Automation   herb/ore, AH prices + form filling, spell ranks, bar layout, chores
    Clash             other addons doing our chores (Questie, Leatrix Plus, AutoTurnIn, RestedXP, Zygor, Guidelime):
                      reads their saved settings defensively, one line at login, /rob clash, selftest line
    Crowded           busy camp nudge: kill/collect goal, at its spot, no count gained for 8 min -> say once, offer /rob skip
    Panel             the companion window (/rob panel): guide lines (ns.Say goes here while it's shown),
                      lore, bag notes (DB.KeepReason/ItemUses), next wand, free upgrades, rep, quest story
    Narrator          quest journal (ns.char.journal: text, giver, zone, times) and quest narration with
                      the game's TTS (C_VoiceChat.SpeakText, both signatures probed); chain lines from DB.Chain;
                      quest givers' words in a voice matching UnitSex("npc"), the rest in the narrator voice
    QuestieBridge     optional: reads Questie if installed, TomTom stand-in
    SelfTest, Commands   /rob selftest (every client API check, run by /rob sync); every /rob command and its help
RidersOfBrohan_Data/      baked data, load-on-demand (generated - never hand-edit except API.lua and Fixes.lua)
  Meta, Quests, NPCs, Items, Services, Nodes, Recipes   <- tools/bake_db.py
  NPCLevels           mob level and rank <- bake_db.py (EverlookDB), tools/import_npc_levels.py (QuestieDB)
  QuestieDrops        every dropper of quest items EverlookDB cuts off at 3 <- tools/import_questie_drops.py
  QuestieQuests       prerequisites as the game checks them: preAny (any one of), ex (pick one, locks
                      the others), nf (new in Forever: id above QuestieDB's Classic list)
                      <- tools/import_questie_quests.py (classic ids only)
  Fixes.lua           hand-made, source-cited corrections (Forever follow-ups, Camping 101); loaded
                      after the generated files, before API.lua
  API.lua             pure lookups (Eligible, Available, FindService, LevelingRecipes...) and the
                      routing core: MobLevel, LevelFit, Camps, ObjectiveSpots, BestSpot (the camp
                      that fits your level), SpotLevel/AreaLevel (estimates), QuestKind, WorkableAt,
                      ReturnsHere, ZoneOverview/ZoneFactor (where to quest), CampingQuests, NamedQuests,
                      Chain (a quest's chain as this character plays it: narrator, quest_story)
mcp/wowguide_mcp/   MCP server + companion app
  server.py           tools (list in INSTRUCTIONS); game.py SavedVariables + plan file;
  db.py               baked data via the addon's own API.lua;
  lookup.py           the fast path for agents: typo-tolerant names over db.py's index (+ dungeons), compact
                      answers (lookup, item_info, zone_info, answer_context); tools/retrieval_audit.py counts calls
  coach.py            the guide's camp, profession, class, party and training coaches (same Lua) for coach_advice;
                      training_summary (get_character's training: can they afford it);
                      party_summary (get_character's party) and quest_score (kill quests x1.2 when
                      grouped, used by local_ai.candidates)
  travel.py           the guide's travel planner (Modules/Logistics.lua L.Travel, same Lua) for travel_plan:
                      world positions from the synced profile (known nodes, inn, zone corners)
  everlook.py/bnet.py online sources (EverlookDB pages, search and query; Blizzard API) and source
                      links; companion.py background AI (auto-plan, /rob ask)
  cache.py            their shared JSON disk cache: thread/process-safe saves, misses expire after a week
  local_ai.py         Ollama / llama.cpp / OpenAI-style servers: facts in, quest order out, our coordinates;
  web.py              the one HTTP helper for AI backends (standard library)
  wowpaths.py         the ONLY place that knows game/data locations: Windows / macOS / Linux (Wine)
                      game folder detection, our data folder, remembered choice, ci_path (reuse a
                      folder that exists with other letter case, for Wine)
  clients.py          the AI apps we connect to (Claude Desktop/Code, ChatGPT desktop/Codex, Gemini CLI,
                      Grok Build, Cursor, Copilot, LM Studio): sign-in, settings file per OS, connect,
                      disconnect, status (used by install.py --connect, system_info, the companion)
ai/                 playbooks the AI reads (served as playbook_*.md by list_research; research.md is
                    also the how_to_research tool and the rob://playbooks/research resource)
skills/             Agent Skills (SKILL.md) for AI apps; clients.install_skills copies them on --connect
tools/              install.py (any OS installer + --ai/--connect), update_forever_api (client names and parameters),
                    guide (the MCP tools as commands; launcher Guide Tool.cmd), check_cache (our names against the game's own cache),
                    migrate_names, crawlers, bake_db (--repair: object rules on baked files), import_npc_levels,
                    import_questie_objects (tools/data/item_objects.json: object names, loot chests),
                    import_questie_drops, import_questie_quests, coverage_report (docs/QA/data-coverage.md),
                    spot_check (our data vs docs/QA/spot-check-reference.txt),
                    integrity (data sweep; the DB tests fail on new findings),
                    route_sim (docs/QA/route-simulation.md: 1-60 for 8 race/class starts), package, read_state,
                    wrong_spots_report (player /rob wrong reports -> a data-fix checklist)
Install.* / Start Companion.* / *.sh   launchers: .cmd Windows, .command macOS, .sh Linux
tests/              run_all.py runs everything: luacheck, ruff, check_api (every name exists on Forever),
                    lint, guide/DB/MCP suites, run_e2e (one player's session, below), spot check
.github/workflows/  ci.yml: run_all.py on Windows, macOS and Linux for every push and PR
docs/QA/            QA_PLAN.md (the cycle), IN_GAME_TEST_PLAN.md, results/, data-coverage.md, route-simulation.md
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
5b. A spot the player marked with `/rob wrong` (same quest and kind - giver, turn-in, objective -
   within 40 yards, `WrongSpots.Match`) is left out in `QuestLocations` (objective spots, the turn-in,
   the giver: another camp or spawn of the NPC, or none), so the arrow, detours, batching and pickups
   all move on; a marked plan step just advances. The MCP side loads the same `WrongSpots.lua`
   (`db.wrong_near`): `quest_spots` / `quest_details` flag and demote those spots and `set_plan` warns.
6. Where to quest next (`recommend_zones`, the AI's plan): `DB.ZoneOverview` counts solo quest XP by
   the zone where the work is done, then weighs it by `DB.ZoneFactor`: staying put beats a zone on
   the same continent, which beats a boat ride. Cities only count when you're in one.
The companion and local AI use the same functions through db.py, so the AI and the arrow agree.

## Travel planner
`Logistics.Travel` compares three ways to reach a point and picks the fastest you can take now; `/rob travel`
prints them for the arrow's target, and a new target 1,500+ yards away gets one chat line when a flight or the
hearthstone saves 2+ minutes (`/rob travel off`). The AI's `travel_plan` tool (`mcp/wowguide_mcp/travel.py`)
loads the same `Logistics.lua`, so its answer and the game's can't differ. Every number is in `L.TRAVEL`:

| Assumption | Value | Source |
|---|---|---|
| Running, no mount | 7 yd/s | the engine's base run speed |
| Riding | the run speed the client reports while you're mounted (`GetUnitSpeed`), kept per character | read-only; UNCONFIRMED that Forever reports the mounted speed like retail (test T4) |
| Flight | 32 yd/s along the straight line x 1.25, plus 30 s to take off and land | our estimates, UNCONFIRMED: nobody has timed a Forever flight yet (test T5) |
| Hearthstone | 10 s cast + 20 s loading, then the faster of ground or flight from the inn | cast time from Classic and retail, UNCONFIRMED for Forever; loading is our estimate |

* **Ground** is the straight line: no roads, mountains or water. Real trips are longer.
* **Flight** uses only flight masters you know (recorded from the flight map, `TAXIMAP_OPENED`): the one nearest
  you and the one nearest the target, on the same continent, assumed connected.
* **Hearthstone** only when it's in your bags, off cooldown (`C_Container.GetItemCooldown(6948)`; listed with
  "ready in N min" otherwise) and we know where the inn is. The spot is recorded read-only when you set the
  hearthstone (`HEARTHSTONE_BOUND`, standing at the innkeeper), when you arrive after hearthing (spell 8690,
  UNCONFIRMED for Forever), or approximately when you walk through the subzone whose client name equals
  `GetBindLocation()` (both client strings, so any language). Until then the inn is "known by name only". A
  changed bind forgets the old spot. Hearthstone toys are left out: no verified Forever list.
* **Another continent**: no boat or zeppelin data, so only the hearthstone is timed. When even that can't be,
  the first line says why (`L.HearthWhyText`: no Hearthstone in your bags, inn unknown or not placed yet, inn not
  on that continent or its continent unknown, or on cooldown); `travel_plan` returns the same words as `why_not_timed`.
* For the AI, `/rob sync` saves `profile.logistics.travel`: your position and the known flight nodes in world
  yards, the inn, the cooldown, your ground speed and every zone's world corners (`rects`), which is how
  Python turns a zone and map percent into yards without the client.

## Why the folders are laid out this way

We looked at restructuring (the owner gave the go-ahead) and kept the layout. What decides it:

* **The game decides the top level.** WoW loads an addon only from a folder in `Interface/AddOns`
  whose name matches its `.toc`. `RidersOfBrohan/` and `RidersOfBrohan_Data/` are those folders, so
  they stay top-level siblings that `tools/install.py --link` links straight into the game. Moving
  them under `src/` or `addons/` would only add a copy or link step on three operating systems.
* **Two addons, on purpose.** The data addon is load-on-demand: about 3.5 MB of quests, NPCs and
  items load only when the guide asks, and a player can update the data without touching the guide.
* **One copy of the logic.** `mcp/` is a normal `uv` Python package that loads the addon's Lua
  (`db.py`, `coach.py`) instead of porting it, so the arrow and the AI can't disagree. That only
  works because the Lua stays plain files at known paths.
* **Modules stay flat.** About 25 modules, each one job, listed in the TOC in load order. Sub-folders
  (Routing/, Coaches/, UI/) would add path noise to the TOC and every test loader for little gain.
  Revisit at around 40 modules, or if two modules start sharing private helpers.
* **Generated vs hand-written is by file, not folder.** In `RidersOfBrohan_Data/` only `API.lua` and
  `NOTICE.md` are hand-written; the rest comes from `tools/`. That rule is in AGENTS.md and the
  bake scripts overwrite only their own files.

What changed instead: the routing core moved into `API.lua` as pure functions with tests, the
coaches got their facts split into `Data/` (with sources), and every tool that rewrites data or
reports has its output under `docs/QA/`.

## Tests
* `run_tests.py` (guide), `run_db_tests.py` (API.lua) and `run_mcp_tests.py` (Python) test one thing at a
  time on `tests/wow_stub.lua`, a fake client that may only define names the Forever client has.
* `run_e2e.py` plays features together as one player: a fresh Human Warrior (Northshire) and Orc Warrior
  (Valley of Trials) from first login, with real starting quests from the data, level-ups and the class
  trainer, a vendor, the flight map, a zone change, a party, combat, `/rob off`, every command in `/rob help`
  and `/reload`s. Each login or reload is a fresh Lua state; the SavedVariables pass between them in the
  client's own file format and are read at the end by `game.py` / `server.get_character`. Its harness (on
  top of the stub) runs timers and tickers after their real delay, OnUpdate frames, a quest log with
  objectives and an NPC's quest list. It checks: no captured errors, no line repeated within a minute,
  silence while off, valid arrow targets, the round-trips, and caps on chat lines. `--transcript` prints
  what the player saw. A new event, window or command belongs in its script (a command missing from it
  fails the test). Findings: `docs/research/2026-12-12_e2e_session.md`.

## Rules of thumb for new work
* **One source of truth.** Logic lives in Lua; the MCP server loads the same Lua (db.py)
  instead of re-implementing it. Data comes from bake_db.py, never hand-written coordinates.
* **New guide feature** = a module in `RidersOfBrohan/Modules`, TOC line, `/rob` command in Commands.lua,
  events via `ns.Log` (so the AI sees them), a pure function for the logic + a test in run_tests.py.
* **New AI ability** = an MCP tool in server.py with `annotations=READ / READ_WEB / WRITES` (+ PLAN_TOOLS
  in companion.py if the background AI may use it) + a line in INSTRUCTIONS + the playbook that says
  when to use it + run_mcp_tests.py. A lookup tool also gets a line in `ai/research.md` (where it sits in
  the source order) and in `skills/wow-forever-guide/SKILL.md`.
* **New AI app** = an entry in `clients.CLIENTS` (settings path per OS from the vendor's docs, entry
  shape), a test in run_mcp_tests.py, a row in SETUP.md section 2 and
  `docs/research/2026-12-12_ai_connections.md`. A companion backend for it goes in `companion.RUNNERS`
  and runs the app's own CLI with its own sign-in.
* **Locale-proof Lua.** The client can be any language: zone data is keyed through `ns.ZoneIDs` /
  `Map.Key` / `Map.CurrentZone`, race by token, professions by skillID, chat patterns from
  GlobalStrings. Only client names in `tests/data/forever_api.txt` that aren't deprecated shims
  (`tests/check_api.py`).
* **Every platform Blizzard ships on.** WoW Forever runs on Windows and macOS (Linux via Wine). Paths come
  from `wowpaths` only (lint rejects drive letters); file names in TOCs/Lua must match case exactly
  (lint checks); OS-specific behaviour (notifications, password store, screenshots) branches on
  `wowpaths.system()` and needs a fallback for the other two.
* **Forever first.** Check APIs against this client (ElvUI's code, Blizzard's) and data against
  Forever sources; Classic/retail memory is wrong often (e.g. Minor Healing Potion is First Aid).
* **Say what's unconfirmed.** Facts with no Forever source (profession ranks, some camp buffs) are
  marked UNCONFIRMED in code and docs, and the in-game test plan has a test that checks each one.
* Before committing: `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
  After a re-bake, run `tools/import_questie_drops.py`, `tools/import_questie_quests.py`,
  `tools/coverage_report.py`, `tools/spot_check.py` and `tools/route_sim.py` (about 2 minutes) and commit their output.
