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
    folder and which addons are installed.
  - `wow-forever-guide-companion`: a background app. When the player types `/rob plan` or finishes a
    plan, it runs an AI (Claude Code, the OpenAI API, or a local model through Ollama, llama.cpp or any
    OpenAI-style server) to write the next plan.
- `tools/install.py`: finds WoW on any OS and installs/updates the addons. Safe to re-run; keeps the
  player's plan. Launchers: `Install.cmd` (Windows), `Install.command` (macOS), `install.sh` (Linux).
- `Start Companion.cmd` / `Start Companion.command` / `start-companion.sh`: launch the companion.
- `docs/`: ARCHITECTURE.md (how the pieces fit), `docs/QA/` (the QA cycle, the in-game test plan,
  test results, the data coverage report and the 1-60 route simulation) and `docs/research/`, notes the AI can read with
  `list_research` (people can keep their own private notes there too; git ignores them).
- `ai/`: playbooks the AI reads (leveling, events, camping, professions).
- Data reports: after a data re-bake run `tools/import_questie_drops.py`, `tools/import_questie_quests.py`,
  `tools/coverage_report.py`, `tools/spot_check.py` and `tools/route_sim.py` (about 2 minutes), and commit
  what they write. `RidersOfBrohan_Data/Fixes.lua` is hand-made: add a line only with a source and a date,
  mark it UNCONFIRMED, and add an in-game test for it.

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

### 3. Choose the companion's AI
**ASK:** "Which AI should write your plans in the background?"
- **Claude Code**, if they have a Claude subscription. Check with `claude --version`; if it's missing,
  they can install it from https://claude.com/claude-code and sign in by running `claude` once.
  Nothing else to configure; the companion detects it.
- **OpenAI API**, if they use ChatGPT. A ChatGPT subscription does NOT include API access. They create
  a key at https://platform.openai.com/api-keys (pay per use, a few cents per plan) and set it
  themselves: Windows `setx OPENAI_API_KEY "sk-..."`; macOS add `export OPENAI_API_KEY=sk-...` to
  `~/.zshrc`; Linux add it to `~/.bashrc`.
- **A model on their own computer** (free, private, no account). **ASK** which program they use, or suggest
  Ollama. Let them install it and download a model themselves, or get their OK first: models are several GB.
  - Ollama: `ollama pull qwen3:8b`, then `... wow-forever-guide-companion --backend ollama --model qwen3:8b --save`
  - llama.cpp: `llama-server -m <model.gguf> -c 8192 --jinja`, then `--backend llamacpp --save`
  - LM Studio / other OpenAI-style server: `--backend local --url http://localhost:1234 --save`

  `--save` remembers the choice for the Start Companion launcher. Check it with `--test-ai`. The game uses
  the same graphics card: about 8B parameters for 12 GB, 4B for 8 GB. If it's slow, use a smaller model.
  Environment variables that do the same: `ROB_AI`, `ROB_LLM_URL`, `ROB_LLM_MODEL`, `ROB_LLM_CONTEXT` (Ollama,
  default 8192), and `ROB_LLM_KEY` for a server that wants a key (the user sets it, never saved by us).
- **None of these**: skip the companion. They can still plan by chatting with their AI app (step 4).

Order it uses: `--backend` > `ROB_AI` > saved choice > Claude Code > OpenAI key > a local server that's running.
Test the companion without changing anything:
```
uv run --directory "<repo>/mcp" wow-forever-guide-companion --dry-run
```

### 4. Connect the user's AI app to the MCP server (optional, for chatting about their character)
The installer printed the exact settings for this machine. All use command `uv` with args
`run --directory <repo>/mcp wow-forever-guide-mcp` (stdio).
- **Claude Code:** `claude mcp add wow-forever-guide -- uv run --directory "<repo>/mcp" wow-forever-guide-mcp`
- **Codex CLI:** add `[mcp_servers.wow-forever-guide]` with `command = "uv"` and that `args` list to
  `~/.codex/config.toml`.
- **Claude Desktop:** add it under `mcpServers` (Settings → Developer → Edit Config).
- **Cursor and other apps:** add a stdio MCP server with the same command.
- **ChatGPT** only connects to internet-hosted servers, not local programs: use the companion with an
  OpenAI key instead.

### 5. First run (tell the user)
1. Start the companion launcher for their system and leave it open (macOS: right-click → Open the
   first time, because macOS blocks downloaded scripts).
2. Start WoW, tick the Riders of Brohan addons, type `/rob` to check, then `/rob plan`.
3. After the notification (1-3 minutes), `/reload`. Follow the arrow.

### 6. Finish
Summarise what was installed, which AI the companion uses, and the in-game commands from SETUP.md.

## Rules for any AI working in this repo
This project wants AI help: read anything, change anything, improve anything. CONTRIBUTING.md has
the spirit and the short ground rules.
- WoW: Forever is NOT Classic or retail. Verify quest XP, NPC locations and items against Forever
  sources: the MCP tools (`get_quest_xp`, `best_xp_quests`, `quest_details`, `find_npc_service`) and
  `docs/research/`. Say when something is unverified.
- Never add features that press keys, move, target, cast, or post or buy on the auction house for the
  player. That's botting and risks their account. Filling in a form the player then submits is fine
  (`Modules/Auction.lua` sets item, amount and price; only the player presses Create Auction).
- Local models (`mcp/wowguide_mcp/local_ai.py`) get facts and a JSON schema, not the full tool set. Keep
  it that way: the model picks and orders quests, our code supplies every zone and coordinate.
- The "giver" of a quest that starts from a looted item is only its turn-in: check `starts_from_item`.
- Per-player files are never committed: `RidersOfBrohan/Data/Plan.lua`, `Data/Companion.lua`
  (empty values live in `Data/Defaults.lua`; the installer creates
  blank files). Never put a player's names, account or personal notes in the repo.
- Every platform: OS paths only through `mcp/wowguide_mcp/wowpaths.py`; file names must match case
  exactly. `docs/ARCHITECTURE.md` explains the layout.
- Before committing: `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
  CI runs the same file on Windows, macOS and Linux. Text files are LF (`.gitattributes`); the lint
  rejects CRLF, a byte-order mark, or TOCs with different Interface numbers.
- New logic gets a pure function and a test (`tests/run_tests.py` for the guide, `run_db_tests.py`
  for API.lua, `run_mcp_tests.py` for the Python side). Anything that needs the real client gets a
  line in `docs/QA/IN_GAME_TEST_PLAN.md` with what the tester should see.
- Routing goes through `DB.BestSpot` / `DB.LevelFit` (the camp that fits the player's level) and
  `Opportunity.Judge` (do / skip / later / group). Don't add another way of picking a spot.
- A fact with no Forever source is marked UNCONFIRMED where it's used, with a test in the in-game
  plan. Don't invent mechanics: no source describes a "campfire reputation", so there isn't one here.
- When someone hands you in-game results (`docs/QA/results/*.md` and `tools/read_state.py` output),
  fix each failure, add a test that would have caught it, and update anything it confirmed or
  corrected.
- After changing addon Lua, re-run the installer (or use `--link` while developing); the player then
  needs `/reload`, or a full restart if files were added.
