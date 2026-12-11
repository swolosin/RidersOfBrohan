# WoW: Forever Guide: setup (works with ChatGPT, Claude, Codex, Cursor and other AI apps)

You get these pieces:
- **ClaudeGuide**: an addon. It shows an arrow above your character, step-by-step chat guidance and quest XP. It also handles chores: quest accept/turn-in, selling junk, swapping in new spell ranks.
- **ClaudeGuideDB**: its quest data (every quest, NPC, trainer, herb/ore spot and recipe for Forever). It replaces Questie: map pins, quest tracker, `/cg find`, `/cg recipes`.
- **ClaudeGuideUI**: an optional interface (unit frames, bars, bags...) your AI can set up for your class and role. It stays off while ElvUI is enabled.
- **An MCP server**: lets your AI app read your character after `/cg sync` and write the plan the arrow follows.

It never presses keys, moves you, targets, casts, or posts auctions.

## 1. Install the addon
1. Copy the `ClaudeGuide`, `ClaudeGuideDB` and `ClaudeGuideUI` folders into
   `C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns\`
2. Questie is no longer needed (ClaudeGuideDB has the quest data). If you keep it, both show map pins.
3. Start WoW (fully restart it if it was running). Type `/cg` to check the addon loaded.

## 2. Install uv (runs the MCP server; one time)
Open PowerShell and run:
```
powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
Close and reopen PowerShell, then test the server.
Replace `C:\WoWForeverGuide` with wherever you unzipped this package:
```
uv run --directory C:\WoWForeverGuide\mcp wow-forever-guide-mcp --help
```
If WoW isn't installed in the default place, set this once and restart your AI app:
```
setx WOW_FOREVER_DIR "D:\Games\World of Warcraft\_forever_"
```

## 3. Start the companion (the automatic way)
The companion is a small program that runs next to the game, like the TSM or Raider.IO desktop apps.
Whenever you sync, it checks your plan. If the plan is finished, outleveled or missing, or you typed
`/cg plan`, it has an AI research and write the next plan. Then it pops a Windows notification, and
you `/reload`.

1. Pick the AI that does the planning:
   - **Claude Code** installed and signed in: nothing to set. It's used automatically and runs on your Claude plan.
   - **OpenAI**: create an API key at platform.openai.com. It's billed per use, a few cents per plan,
     and is separate from a ChatGPT subscription. Run once: `setx OPENAI_API_KEY sk-...`
     Optional: `setx OPENAI_MODEL <model name>`.
2. Double-click **`Start Companion.cmd`** before you play, and leave its window open.
3. In game: `/cg plan`. About 1-3 minutes later the notification says the plan is ready; then `/reload`.

The companion only reads and writes the addon's files. It never touches the game itself.

## 4. Or connect your AI app (talk to it yourself)
Every app uses the same command: **`uv`** with arguments **`run --directory C:\WoWForeverGuide\mcp wow-forever-guide-mcp`**.

**ChatGPT desktop app** (the website can't reach programs on your PC):
1. Go to Settings → MCP servers (on some versions: Settings → Connectors → Advanced / Developer mode).
2. Add a server: type **STDIO**, command `uv`, arguments as above.
3. Start a new chat and check the tools appear. Some versions have a known bug where local tools don't show up in chats; if so, use Codex or Claude below.

**Claude Desktop**: Settings → Developer → Edit Config. Add:
```json
{ "mcpServers": { "wow-forever-guide": { "command": "uv",
  "args": ["run", "--directory", "C:\\WoWForeverGuide\\mcp", "wow-forever-guide-mcp"] } } }
```
**Claude Code**:
```
claude mcp add wow-forever-guide -- uv run --directory C:\WoWForeverGuide\mcp wow-forever-guide-mcp
```
**Codex CLI**: in `~/.codex/config.toml` add:
```toml
[mcp_servers.wow-forever-guide]
command = "uv"
args = ["run", "--directory", "C:\\WoWForeverGuide\\mcp", "wow-forever-guide-mcp"]
```
**Cursor and other MCP apps:** add a stdio server with the same command.

## 5. Use it by chatting
1. In game: `/cg sync`. It saves your character and reloads the UI; the game only writes files on reload or logout.
2. In your AI app say: **"plan my session"**. It reads your character, checks real Forever XP, and writes your plan.
3. In game: `/reload`. Follow the arrow.
4. When the plan runs out, the addon tells you. Do `/cg sync` again, ask for a new plan, then `/reload`.

| In game | What it does |
|---|---|
| `/cg` | help |
| `/cg plan` | ask the companion for a new plan (`/reload` when it's ready) |
| `/cg questing on` / `/cg questing off` | off hides the arrow; on re-syncs and finds your place in the plan |
| `/cg quests` | your quest log ranked by XP |
| `/cg cleanup` then `/cg cleanup yes` | drop quests that aren't on your plan |
| `/cg ranks` | put your newest spell ranks on your bars (also happens automatically) |
| `/cg auto on` / `/cg auto off` | quest accept/turn-in, vendor selling, repair (hold Shift at an NPC to do it yourself) |
| `/cg ah` | what's worth posting on the auction house |
| `/cg skip`, `/cg next` | skip the current step, repeat the instruction |
| Shift-drag the arrow | move it (`/cg arrow reset` puts it back) |

## What the AI can do (MCP tools)

| Tool | What it does |
|---|---|
| `get_character` | level, XP, rested, zone, quests with XP, professions, bags, spells, talents, recent events, addon errors |
| `get_plan`, `set_plan` | read or write the arrow's plan; you `/reload` after a write |
| `get_quest_xp`, `best_xp_quests` | real Forever quest XP, traced from millions of player sessions |
| `get_prices` | auction prices (needs TradeSkillMaster and its desktop app) |
| `screenshot_game` | a picture of the WoW window only; anything on top of it, like a chat app, gets captured too |
| `list_research`, `read_research` | saved Forever leveling routes, quest walkthroughs, class notes |
