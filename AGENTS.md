# AGENTS.md: setup instructions for an AI assistant

You are setting up **Riders of Brohan** (an AI leveling coach for WoW: Forever) for the user. It runs
wherever Blizzard ships the game: **Windows** and **macOS**, plus **Linux** when WoW runs in Wine,
Lutris, Steam/Proton or Bottles. Work out which system you're on first and give steps for that
system only. Work through the steps in order and verify each one. Ask the user only where it says
**ASK**. Explain what you're doing in plain words; the user is a gamer, not necessarily a developer.

Never type the user's passwords or API keys yourself. When a step needs a secret, give the user the
exact command to run themselves.

## What this repo is
- `RidersOfBrohan/`, `RidersOfBrohan_Data/`, `RidersOfBrohan_UI/`: the three WoW addons (Lua): the
  guide (arrow, plan, tracker), its baked Forever quest/NPC/recipe data, and an optional interface.
- `mcp/`: a Python package with two programs:
  - `wow-forever-guide-mcp`: an MCP server. It lets an AI app read the character (after `/rob sync`)
    and write the plan file the in-game arrow follows. Tool `system_info` reports the OS, the WoW
    folder and which addons are installed.
  - `wow-forever-guide-companion`: a background app. When the player types `/rob plan` or finishes a
    plan, it runs an AI (Claude Code or the OpenAI API) to write the next plan.
- `tools/install.py`: finds WoW on any OS and installs/updates the addons. Safe to re-run; keeps the
  player's plan. Launchers: `Install.cmd` (Windows), `Install.command` (macOS), `install.sh` (Linux).
- `Start Companion.cmd` / `Start Companion.command` / `start-companion.sh`: launch the companion.
- `docs/`: ARCHITECTURE.md (how the pieces fit) and `docs/research/`, notes the
  AI can read with `list_research` (people can keep their own private notes there too; git ignores them).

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
- **Neither**: skip the companion. They can still plan by chatting with their AI app (step 4).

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
2. Start WoW, tick the three Riders of Brohan addons, type `/rob` to check, then `/rob plan`.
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
  player. That's botting and risks their account.
- Per-player files are never committed: `RidersOfBrohan/Data/Plan.lua`, `Data/Companion.lua`,
  `RidersOfBrohan_UI/Data/UIPlan.lua` (empty values live in `Data/Defaults.lua`; the installer creates
  blank files). Never put a player's names, account or personal notes in the repo.
- Every platform: OS paths only through `mcp/wowguide_mcp/wowpaths.py`; file names must match case
  exactly. `docs/ARCHITECTURE.md` explains the layout.
- Before committing: `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
- After changing addon Lua, re-run the installer (or use `--link` while developing); the player then
  needs `/reload`, or a full restart if files were added.
