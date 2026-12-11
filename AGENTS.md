# AGENTS.md: setup instructions for an AI assistant

You are setting up **WoW: Forever Guide** for the user on **Windows**. Work through the steps in
order and verify each one. Ask the user only where it says **ASK**. Explain what you're doing in
plain words; the user is a gamer, not necessarily a developer.

Never type the user's passwords or API keys yourself. When a step needs a secret, give the user
the exact command to run themselves.

## What this repo is
- `ClaudeGuide/`: the WoW addon (Lua). It gets installed into the game's AddOns folder.
- `mcp/`: a Python package with two programs:
  - `wow-forever-guide-mcp`: an MCP server. It lets an AI app read the character (after `/cg sync`)
    and write the plan file the in-game arrow follows.
  - `wow-forever-guide-companion`: a background app. When the player types `/cg plan` or finishes a
    plan, it runs an AI (Claude Code or the OpenAI API) to write the next plan.
- `tools/install.ps1`: copies the addon into the game. Safe to re-run; keeps the player's plan.
- `Start Companion.cmd`: launches the companion.
- `docs/research/`: WoW: Forever leveling research the AI planner can read.

## Steps

### 1. Find WoW: Forever
The default location is `C:\Program Files (x86)\World of Warcraft\_forever_`; check that it contains `Wow.exe`.
If it isn't there, look for `_forever_` folders on the other drives, or **ASK** the user where WoW is installed.

### 2. Install the addon
```
powershell -ExecutionPolicy Bypass -File tools\install.ps1 [-Wow "<path to _forever_>"]
```
**ASK** the user to fully close WoW first if it's running, because the game only loads new addon files at startup.

### 3. Recommended addons
**Questie** and **QuestieDB** for WoW: Forever give quest locations and real Forever quest XP; the
guide works without them but plans better with them. **ASK** whether they're installed (check
`Interface\AddOns\Questie` and `Interface\AddOns\QuestieDB`). If not, tell the user to install them
through the CurseForge app or their usual addon manager. Don't download addons yourself.

### 4. Install uv (runs the Python side)
If `uv --version` fails, run:
```
powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
Open a new terminal, or add `%USERPROFILE%\.local\bin` to PATH for this session. Then verify:
```
uv run --directory "<repo>\mcp" wow-forever-guide-mcp --help
```

### 5. Choose the companion's AI
**ASK:** "Which AI should write your plans in the background?"
- **Claude Code**, if they have a Claude subscription. Check with `claude --version`; if it's missing,
  they can install it from https://claude.com/claude-code and sign in by running `claude` once.
  Nothing else to configure; the companion detects it.
- **OpenAI API**, if they use ChatGPT. Note that a ChatGPT subscription does NOT include API access.
  They create a key at https://platform.openai.com/api-keys (pay per use, a few cents per plan) and
  run this themselves: `setx OPENAI_API_KEY "sk-..."`. Optionally: `setx OPENAI_MODEL "<model>"`.
- **Neither**: skip the companion. They can still plan by chatting with their AI app (step 6).

Test the companion without changing anything:
```
uv run --directory "<repo>\mcp" wow-forever-guide-companion --dry-run
```
It should print "Companion watching ..." and exit.

### 6. Connect the user's AI chat app to the MCP server (optional, for chatting about their character)
Use command `uv` with args `run --directory <repo>\mcp wow-forever-guide-mcp` (stdio).
- **Claude Code:** `claude mcp add wow-forever-guide -- uv run --directory "<repo>\mcp" wow-forever-guide-mcp`
- **Codex CLI:** add `[mcp_servers.wow-forever-guide]` with `command = "uv"` and that `args` list to
  `~/.codex/config.toml`.
- **ChatGPT desktop app:** Settings → MCP servers / Connectors → add a STDIO server with the same
  command. This needs the desktop app; the website can't reach local programs.
- **Claude Desktop:** add it under `mcpServers` in its config (Settings → Developer → Edit Config).
- **Cursor and other apps:** add a stdio MCP server with the same command.

If WoW isn't in the default location, the server needs the `WOW_FOREVER_DIR` environment variable;
`install.ps1 -Wow` sets it with `setx`.

### 7. First run (tell the user)
1. Double-click `Start Companion.cmd` and leave it open.
2. Start WoW. Type `/cg` to check the addon loaded, then `/cg plan`.
3. After the chime or notification (1-3 minutes), `/reload`. Follow the arrow.

### 8. Finish
Summarise what was installed, which AI the companion uses, and the in-game commands from README.md.

## Rules for any AI working in this repo
- WoW: Forever is NOT Classic or retail. Verify quest XP, NPC locations and items against Forever
  sources: the MCP tools `get_quest_xp` / `best_xp_quests`, `docs/research/`, and
  wowhead.com/forever/... pages.
- Never add features that press keys, move, target, cast, or post or buy on the auction house for the
  player. That's botting and risks their account.
- After changing addon Lua, re-run `tools\install.ps1`; the player then needs `/reload`, or a full
  restart if files were added.
