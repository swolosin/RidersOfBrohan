# AGENTS.md: setup instructions for an AI assistant

You are setting up **Riders of Brohan** (an AI leveling coach for WoW: Forever) for the user. It runs
wherever Blizzard ships the game: **Windows** and **macOS**, plus **Linux** when WoW runs in Wine,
Lutris, Steam/Proton or Bottles. Work out which system you're on first and give steps for that
system only. Work through the steps in order and verify each one. Ask the user only where it says
**ASK**. Explain what you're doing in plain words; the user is a gamer, not necessarily a developer.

Never type the user's passwords or API keys yourself. When a step needs a secret, give the user the
exact command to run themselves.

## What this repo is
- `RidersOfBrohan/`, `RidersOfBrohan_Data/`: the two WoW addons (Lua): the guide (arrow, plan,
  tracker) and its baked Forever quest/NPC/recipe data. There is no interface addon; players keep theirs.
- `mcp/`: a Python package with two programs:
  - `wow-forever-guide-mcp`: an MCP server. It lets an AI app read the character (after `/rob sync`)
    and write the plan file the in-game arrow follows. Tool `system_info` reports the OS, the WoW
    folder, which addons are installed and which AI apps are installed and connected. Tool `travel_plan`
    gives the fastest way to a zone x/y or a quest (run or ride, known flight paths, hearthstone) by
    loading the addon's own `Logistics.lua`, the same planner as `/rob travel`.
  - `wow-forever-guide-companion`: a background app. When the player types `/rob plan` or finishes a
    plan, it runs an AI to write the next plan: Claude Code, Codex (ChatGPT plan), Gemini CLI or Grok
    Build with the user's own sign-in, a local model (Ollama, llama.cpp, LM Studio), or the OpenAI API.
- `tools/install.py`: finds WoW on any OS and installs/updates the addons. Safe to re-run; keeps the
  player's plan. Also connects AI apps (`--ai`, `--connect`, `--disconnect`; the table of apps and
  their settings files per OS is `mcp/wowguide_mcp/clients.py`). Launchers: `Install.cmd` (Windows),
  `Install.command` (macOS), `install.sh` (Linux).
- `Guide Tool.cmd` (`tools/guide.py`): the MCP tools as commands, for AI apps that can run commands on this
  computer but can't connect to the MCP server (Grok Bot). If you're such an app: run it without arguments
  for the list, `help <tool>` for one tool, then `<tool> name=value` or `<tool> @arguments.json`.
- `Start Companion.cmd` / `Start Companion.command` / `start-companion.sh`: launch the companion.
- `docs/`: ARCHITECTURE.md (how the pieces fit), `docs/QA/` (the QA cycle, the in-game test plan,
  test results, the data coverage report and the 1-60 route simulation) and `docs/research/`, notes the AI can read with
  `list_research` (people can keep their own private notes there too; git ignores them).
- `ai/`: playbooks the AI reads (leveling, events, camping, professions, research: where to look things up).
- `skills/wow-forever-guide/SKILL.md`: the short guide every connected AI app gets as a skill (Agent Skills
  format). `--connect` copies it into the app's skills folder where the app has one.
- Object spots: `tools/import_questie_objects.py` writes `tools/data/item_objects.json` (object names, which
  objects are random-loot chests) that `tools/bake_db.py` reads; without the EverlookDB cache,
  `bake_db.py --repair <foreverItemDB.lua> <foreverObjectDB.lua>` re-applies the object rules to the baked files.
- Data reports: after a data re-bake run `tools/import_questie_drops.py`, `tools/import_questie_quests.py`
  (with `--classic <classicQuestDB.lua>`: the "new in Forever" cut-off),
  `tools/coverage_report.py`, `tools/spot_check.py` and `tools/route_sim.py` (about 2 minutes), and commit
  what they write. `tools/integrity.py` sweeps the baked data (missing NPCs/items, inverted levels, prereq
  cycles, bad coordinates); `tests/run_db_tests.py` fails on any finding outside its KNOWN list. `tools/retrieval_audit.py` counts the MCP calls 25 player questions need (after changing
  lookup tools, update `docs/research/2026-12-12_mcp_retrieval_audit.md`). `RidersOfBrohan_Data/Fixes.lua` is hand-made: add a line only with a source and a date,
  mark it UNCONFIRMED, and add an in-game test for it.

## MCP tools
Every tool `mcp/wowguide_mcp/server.py` registers (offline unless marked online):
- `answer_context`: one call to start: character, quest log with where to go, quests nearby, services, best zones, alerts.
- `lookup`: anything by name (quest, NPC, item, recipe, zone, dungeon, service), typos fine, facts in one call.
- `item_info`, `zone_info`: an item's drops, nodes, vendors, uses and keep/sell; a zone's quests for the level, flight masters, inns.
- `list_characters`, `get_character`: synced characters; one character's full state (quests, bags, spells, party, training, errors).
- `get_plan`, `set_plan`: read or write the arrow's plan (player `/reload`s).
- `set_bars`: propose bars and macros (applied only by `/rob bars yes`).
- `set_focus`: map mode, gathering spots, whether the addon may add quests.
- `available_quests`: quests the character can pick up now.
- `quest_details`, `quest_spots`: giver, turn-in, objectives, XP, `new_in_forever`; every place to work a quest, best first.
- `quest_story`, `quest_history`: the chain and how the player got here; the quest journal.
- `wrong_spots`: spots the player marked with `/rob wrong`.
- `coach_advice`: the camp, profession, class, party and training coaches' lines.
- `recommend_zones`: zones ranked by solo quest XP at the level.
- `travel_plan`: fastest way to a zone x/y or a quest (run or ride, known flight paths, hearthstone), via `Logistics.lua`, the same planner as `/rob travel`.
- `find_npc_service`: nearest NPCs for a service.
- `profession_plan`, `gathering_spots`: what to craft next; best herb/ore areas for a skill.
- `get_quest_xp`, `best_xp_quests`: Forever quest XP and level; highest-XP quests in a level range.
- `search_forever_db`: plain name matches with ids.
- `get_prices`: TradeSkillMaster auction prices.
- `screenshot_game`: the WoW window only (ask the player first).
- `system_info`: OS, WoW folder, installed addons, installed and connected AI apps.
- `list_research`, `read_research`: notes in `docs/research/` and the `ai/` playbooks.
- `source_links`, `how_to_research`: Wowhead Forever / EverlookDB pages for ids; the source order.
- `everlook_search`, `everlook_query`: online, EverlookDB search and table queries.
- `quest_locations`, `npc_info`, `item_sources`: online, EverlookDB positions, spawns, drops.
- `blizzard_quests`, `blizzard_zone_quests`: online, Blizzard's Game Data API for Forever quests.

## Steps

### 1. Install uv (runs the Python side)
If `uv --version` fails:
- Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`

Open a new terminal (or add `~/.local/bin` to PATH for this session), then check `uv --version`.

### 2. Find WoW and install the addons
**ASK** the user to fully close WoW first; the game only loads new addon files at startup. Then:
```
uv run --directory "<repo>/mcp" python "<repo>/tools/install.py"
```
It detects the game (Windows registry and drives, `/Applications` on macOS, Wine prefixes on Linux).
If it says WoW wasn't found, **ASK** where WoW is installed and re-run with `--wow "<folder>"`.
It remembers the folder for the MCP server and companion. `--check` reports without changing anything.

### 3. Connect the user's AI apps to the MCP server
Subscription sign-in first: the user's own Claude, ChatGPT, Google, Grok or Copilot account. Don't
send them to buy an API key when they already have one of these apps.
```
uv run --directory "<repo>/mcp" python "<repo>/tools/install.py" --ai
```
lists the supported apps on this computer and whether each is connected. **ASK** which ones to
connect (or "all"), then:
```
uv run --directory "<repo>/mcp" python "<repo>/tools/install.py" --connect <ids or all>
```
It edits only our `wow-forever-guide` entry in each app's settings (keeps the newest few time-stamped
`.bak-<time>` copies, swaps the file in atomically, never overwrites a file it can't parse; `--ai` shows
an entry pointing at an old folder or a bare `uv` as "out of date" and `--connect` fixes it) and uses `claude mcp add --scope user` for Claude Code. It also copies our skill
(`skills/wow-forever-guide`) into the app's skills folder: `~/.claude/skills` (Claude Code),
`~/.agents/skills` (Codex), `~/.gemini/skills`, `~/.cursor/skills`, `$COPILOT_HOME/skills`. Claude Desktop
and claude.ai take it as an upload: `--skill-zip` makes the zip. The user restarts the app.
- Ids: `claude-desktop`, `claude-code`, `codex` (ChatGPT desktop app, Codex CLI and IDE extension
  share it), `gemini`, `grok`, `cursor` (also the Grok Build agents window), `copilot`, `lmstudio`.
- **ChatGPT in a browser** only takes internet-hosted servers; use the ChatGPT desktop app or Codex.
- **Grok Bot** can't connect to this computer's servers; it uses `Guide Tool.cmd` (SETUP.md, section 2). Tell the
  user to keep its "Execution on this computer" on **Ask every time**.
- If an app isn't in the list, add a stdio MCP server with the command `--ai` / SETUP.md section 2
  shows (full path to `uv`, args `run --quiet --directory <repo>/mcp wow-forever-guide-mcp`).
- Research and sources per vendor and OS: `docs/research/2026-12-12_ai_connections.md`.

### 4. Choose the companion's AI (background planning)
**ASK:** "Which AI should write your plans in the background?"
- **An app they're signed in to:** `claude` (Claude Code; check `claude --version`), `codex`
  (`codex --version`, signed in with ChatGPT), `gemini`, `grok`. The last three need step 3 done for
  them. The companion picks the first one it finds; to choose:
  `uv run --directory "<repo>/mcp" wow-forever-guide-companion --backend <name> --save`.
  codex, gemini and grok are UNCONFIRMED until a real plan has run: if one fails, show the user the
  error from the companion window and fall back to another.
- **A model on their own computer** (free, private, no account). **ASK** which program they use, or suggest
  Ollama. Let them install it and download a model themselves, or get their OK first: models are several GB.
  - Ollama: `ollama pull qwen3:8b`, then `... wow-forever-guide-companion --backend ollama --model qwen3:8b --save`
  - llama.cpp: `llama-server -m <model.gguf> -c 8192 --jinja`, then `--backend llamacpp --save`
  - LM Studio / other OpenAI-style server: `--backend local --url http://localhost:1234 --save`

  Check it with `--test-ai`. The game uses the same graphics card: about 8B parameters for 12 GB, 4B for
  8 GB. Environment variables that do the same: `ROB_AI`, `ROB_LLM_URL`, `ROB_LLM_MODEL`,
  `ROB_LLM_CONTEXT` (Ollama, default 8192), and `ROB_LLM_KEY` for a server that wants a key (the user
  sets it, never saved by us).
- **OpenAI API key** only if they want it: billed per use, separate from ChatGPT plans. They set
  `OPENAI_API_KEY` themselves; then `--backend openai --save`.
- **None of these**: skip the companion. They can still plan by chatting with their AI app (step 3).

Order it uses: `--backend` > `ROB_AI` > saved choice > Claude Code > Codex > Gemini > Grok (connected
ones) > a local server that's running > OpenAI key. Test without changing anything:
```
uv run --directory "<repo>/mcp" wow-forever-guide-companion --dry-run
```

### 5. First run (tell the user)
1. Start the companion launcher for their system and leave it open (macOS: right-click → Open the
   first time, because macOS blocks downloaded scripts; on Sequoia and later System Settings > Privacy &
   Security > Open Anyway, or `bash "Start Companion.command"` in Terminal).
2. Start WoW, tick the Riders of Brohan addons, type `/rob` to check, then `/rob plan`.
3. After the notification (1-3 minutes), `/reload`. Follow the arrow.

### 6. Finish
Summarise what was installed, which AI the companion uses, and the in-game commands from SETUP.md.

## Rules for any AI working in this repo
This project wants AI help: read anything, change anything, improve anything. CONTRIBUTING.md has
the spirit and the short ground rules.
- WoW: Forever is NOT Classic or retail. Verify quest XP, NPC locations and items against Forever
  sources: the MCP tools (`answer_context` to start, `lookup` to find anything by name with typos and get its
  facts in one call, `item_info`, `zone_info`, `search_forever_db`, `get_quest_xp`, `quest_details`,
  `find_npc_service`, `everlook_search` / `everlook_query` online) and `docs/research/`. `ai/research.md`
  (the `how_to_research` tool) is the source order and the check that a page is about Forever. Say when
  something is unverified.
- Wowhead: link to its Forever pages (`source_links`) and let the AI app read them with its own web
  tool. Our code doesn't fetch or scrape Wowhead (the owner's decision, `docs/ROADMAP.md`).
- Never add features that press keys, move, target, cast, or post or buy on the auction house for the
  player. That's botting and risks their account. Filling in a form the player then submits is fine
  (`Modules/Auction.lua` sets item, amount and price; only the player presses Create Auction).
  Trainers are read, never used: `Modules/Trainer.lua` reads the class trainer list the player opened
  for `/rob train`; never call `BuyTrainerService` or any other purchase.
- Local models (`mcp/wowguide_mcp/local_ai.py`) get facts and a JSON schema, not the full tool set. Keep
  it that way: the model picks and orders quests, our code supplies every zone and coordinate. For
  questions (`/rob ask`) they get a few read-only lookups (`ASK_TOOLS`), including `lookup`, `item_info`,
  `zone_info`, `search_forever_db` and `everlook_search`, since they have no web search of their own.
- Travel speeds and overheads live only in `L.TRAVEL` (`Modules/Logistics.lua`), documented in
  `docs/ARCHITECTURE.md` ("Travel planner"). The Python side loads that Lua; never copy the numbers.
  Flight speed and the hearthstone's spell ID are UNCONFIRMED for Forever until someone times one.
- The "giver" of a quest that starts from a looted item is only its turn-in: check `starts_from_item`.
- Per-player files are never committed: `RidersOfBrohan/Data/Plan.lua`, `Data/Companion.lua`
  (empty values live in `Data/Defaults.lua`; the installer creates
  blank files). Never put a player's names, account or personal notes in the repo.
- Every platform: OS paths only through `mcp/wowguide_mcp/wowpaths.py` (game and data folders) and
  `mcp/wowguide_mcp/clients.py` (AI apps' settings files); file names must match case exactly.
  `docs/ARCHITECTURE.md` explains the layout.
- Addon Lua: only names that exist on the Forever client and aren't `Blizzard_Deprecated*` shims
  (`tests/check_api.py`, which also checks argument counts, event payloads and return order; refresh the
  lists with `tools/update_forever_api.py` after a client patch. `tools/check_cache.py` compares our quest and NPC
  names with what the game on this PC has seen). Never match English
  game text: key data by ids (zone ids via `Map.Key` / `Map.CurrentZone`, race tokens, profession
  skillIDs) and build chat patterns from GlobalStrings. Why: `docs/research/2026-12-12_code_review_and_addon_survey.md`.
- Python: `ruff check .` must pass (`ruff.toml`); open files with `encoding="utf-8"` and pass `check=`
  to `subprocess.run`. The installer uses the standard library only.
- AI connections: subscription sign-in first; an API key only where the vendor offers nothing else, and
  say so. New app: add it to `clients.CLIENTS` with its settings path per OS from the vendor's docs, a
  test in `run_mcp_tests.py`, and a row in SETUP.md and the research note.
- Before committing: `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
  It runs luacheck, ruff, `check_api`, `lint`, `run_tests` (guide Lua), `run_db_tests` (API.lua and the
  baked data), `run_mcp_tests` (Python side, plus the README check: every `/rob` command and MCP tool
  must be in README.md), `run_e2e` (one player's session) and `tools/spot_check.py --strict`.
  CI runs the same file on Windows, macOS and Linux. Text files are LF (`.gitattributes`); the lint
  rejects CRLF, a byte-order mark, or TOCs with different Interface numbers.
- Hot paths stay cheap (`docs/research/2026-12-12_performance.md`): no new table or closure per frame or per
  event; debounce event storms (QUEST_LOG_UPDATE, BAG_UPDATE_DELAYED) with a timer; read the quest log once
  per pick (`State.Pass`); `QuestLocations` caches `DB.BestSpot` answers. Anything saved per character or
  account gets a cap. `/rob perf on` times every module in game.
- A feature that reacts to events, windows or commands also gets a step in `tests/run_e2e.py`, the
  end-to-end session (a fresh character from first login, every command in `/rob help`, `/reload`s):
  no errors, no repeated lines, silence while `/rob off`. `--transcript` shows what a new player sees.
- New logic gets a pure function and a test (`tests/run_tests.py` for the guide, `run_db_tests.py`
  for API.lua, `run_mcp_tests.py` for the Python side). Anything that needs the real client gets a
  line in `docs/QA/IN_GAME_TEST_PLAN.md` with what the tester should see.
- Routing goes through `DB.BestSpot` / `DB.LevelFit` (the camp that fits the player's level) and
  `Opportunity.Judge` (do / skip / later / group), with `DB.NextCamp` for an NPC's next camp when the
  player marked a spot wrong (`/rob wrong`, filtered in one place: `QuestLocations.lua`). Don't add
  another way of picking a spot.
- A fact with no Forever source is marked UNCONFIRMED where it's used, with a test in the in-game
  plan. Don't invent mechanics: no source describes a "campfire reputation", so there isn't one here.
- When someone hands you in-game results (`docs/QA/results/*.md` and `tools/read_state.py` output),
  fix each failure, add a test that would have caught it, and update anything it confirmed or
  corrected.
- After changing addon Lua, re-run the installer (or use `--link` while developing); the player then
  needs `/reload`, or a full restart if files were added.
