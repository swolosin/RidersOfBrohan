# Architecture

Three addons, one MCP server, one data pipeline. The addon is the instant brain (reacts in game);
the AI is the deep brain (reasons on synced state, writes plans/settings the player applies).

```
RidersOfBrohan/        the guide (always on)               -> junctioned into the game's AddOns
  Core.lua            namespace, events (ns:On), saved vars, error capture, ns.Log (events for the AI)
  Data/               AI-written plan (Plan.lua), companion status, static tables
  Modules/
    Map, State        position/zone maths; everything about the character (snapshot for the AI)
    QuestData         bridge to RidersOfBrohan_Data (loads it, caches Available/InLog/Completed)
    QuestLocations    where to go for a quest: our data first, Questie fallback  <- arrow uses this
    Focus             map modes (focus/nearby/all), gathering hotspots, pop-up settings
    Pins, Tracker,    map pins, quest tracker, tooltips (replace Questie's UI)
    QuestTooltips
    Opportunity       off-plan quest pop-ups with do/skip advice
    Guide, Arrow      picks the next goal (AI plan > quest log > nearby quests) and points at it
    Gathering, Auction, Ranks, Bars, Automation   herb/ore, AH advice, spell ranks, bar layout, chores
    QuestieBridge     optional: reads Questie if installed, TomTom stand-in
    SelfTest, Commands
RidersOfBrohan_Data/      baked data, load-on-demand (generated - never hand-edit except API.lua)
  Meta, Quests, NPCs, Items, Services, Nodes, Recipes   <- tools/bake_db.py
  API.lua             pure lookups (Eligible, Available, FindService, LevelingRecipes...)
RidersOfBrohan_UI/      interface suite (ElvUI replacement); standby while ElvUI/Tukui run
  Core/               Init (modules), Forever (client quirks + API shims), Safe (secret values),
                      Settings (schema + presets + deltas), Movers, Style, Scale, AIBridge, Commands
  Modules/            UnitFrames, GroupFrames, Castbar, Auras, ActionBars, Nameplates, InfoBar,
                      Minimap, Tooltip, Bags, Chat
  Config/Window.lua   the settings window (rows generated from the schema)
mcp/wowguide_mcp/   MCP server + companion app
  server.py           tools (list in INSTRUCTIONS); game.py SavedVariables + plan file;
  db.py               baked data via the addon's own API.lua; ui.py UI schema/presets/proposals;
  everlook.py/bnet.py online sources; companion.py background AI (auto-plan, /rob ask)
  wowpaths.py         the ONLY place that knows OS locations: Windows / macOS / Linux (Wine)
                      game folder detection, our data folder, remembered choice
ai/                 playbooks the AI reads (served as playbook_*.md by list_research)
tools/              install.py (any OS installer), migrate_names, crawlers, bake_db, package, read_state
Install.* / Start Companion.* / *.sh   launchers: .cmd Windows, .command macOS, .sh Linux
tests/              run_all.py runs everything: luacheck, lint, guide/UI/DB/MCP suites
```

## Rules of thumb for new work
* **One source of truth.** Logic lives in Lua; the MCP server loads the same Lua (db.py, ui.py)
  instead of re-implementing it. Data comes from bake_db.py, never hand-written coordinates.
* **New guide feature** = a module in `RidersOfBrohan/Modules`, TOC line, `/rob` command in Commands.lua,
  events via `ns.Log` (so the AI sees them), a pure function for the logic + a test in run_tests.py.
* **New UI module** = `ns:NewModule(name, order>=10)`, settings via `Settings.Define` (the window and
  the AI pick them up automatically), positions via `Movers.Register`, secure changes through
  `SecureQueue.Run`, client API differences in `Core/Forever.lua`.
* **New AI ability** = an MCP tool in server.py (+ PLAN_TOOLS in companion.py if the background AI
  may use it) + a line in INSTRUCTIONS + the playbook that says when to use it + run_mcp_tests.py.
* **Every platform Blizzard ships on.** WoW Forever runs on Windows and macOS (Linux via Wine). Paths come
  from `wowpaths` only (lint rejects drive letters); file names in TOCs/Lua must match case exactly
  (lint checks); OS-specific behaviour (notifications, password store, screenshots) branches on
  `wowpaths.system()` and needs a fallback for the other two.
* **Forever first.** Check APIs against this client (ElvUI's code, Blizzard's) and data against
  Forever sources; Classic/retail memory is wrong often (e.g. Minor Healing Potion is First Aid).
* Before committing: `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
