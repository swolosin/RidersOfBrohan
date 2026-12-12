# Riders of Brohan: setup (Windows, macOS, Linux; works with Claude, OpenAI, Codex, Cursor, Ollama, llama.cpp and other AI apps)

You get these pieces:
- **RidersOfBrohan**: an addon. It shows an arrow above your character, step-by-step chat guidance and quest XP. It also handles chores: quest accept/turn-in, selling junk, swapping in new spell ranks.
- **RidersOfBrohan_Data**: its quest data (every quest, NPC, trainer, herb/ore spot and recipe for Forever). It replaces Questie: map pins, quest tracker, `/rob find`, `/rob recipes`.
- **An MCP server**: lets your AI app read your character after `/rob sync` and write the plan the arrow follows.

It never presses keys, moves you, targets, casts, or posts auctions.

## 1. Install (Windows, macOS, or Linux)
Close WoW first. Unzip this package anywhere you like (not inside the game folder), then run the installer for your system.
It finds WoW Forever, copies the addons into `Interface/AddOns`, keeps your current plan when you update, and
prints the exact settings to connect your AI app on this computer.

| System | Do this |
|---|---|
| **Windows** | Double-click **`Install.cmd`** |
| **macOS** | Right-click **`Install.command`** → **Open** → **Open** (macOS blocks downloaded scripts on a plain double-click the first time) |
| **Linux** (WoW in Lutris, Steam/Proton, Bottles or Wine) | In a terminal: `./install.sh` |

If it can't find WoW it asks for the folder. You can also pass it: `--wow "<your World of Warcraft folder>"`.
Usual places: Windows `C:\Program Files (x86)\World of Warcraft`, macOS `/Applications/World of Warcraft`,
Linux inside your Wine prefix's `drive_c/Program Files (x86)/World of Warcraft`.

The installer needs **uv**, a one-time install that also runs the AI tools. If it's missing, the installer shows the command:
- Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- macOS / Linux (Terminal): `curl -LsSf https://astral.sh/uv/install.sh | sh`

Then fully restart WoW, tick the **Riders of Brohan** addons in the AddOns list, and type `/rob` in game.
Questie is no longer needed (RidersOfBrohan_Data has the quest data). If you keep it, both show map pins.

To update later: unzip the new version and run the installer again.

## 2. Start the companion (the automatic way)
The companion is a small program that runs next to the game, like the TSM or Raider.IO desktop apps.
Whenever you sync, it checks your plan. If the plan is finished, outleveled or missing, or you typed
`/rob plan`, it has an AI research and write the next plan. Then it shows a desktop notification, and
you `/reload`.

1. Pick the AI that does the planning:
   - **Claude Code** installed and signed in: nothing to set. It's used automatically and runs on your Claude plan.
   - **OpenAI**: create an API key at platform.openai.com. It's billed per use, a few cents per plan,
     and is separate from a ChatGPT subscription. Set it once:
     - Windows: `setx OPENAI_API_KEY sk-...`
     - macOS: add `export OPENAI_API_KEY=sk-...` to `~/.zshrc`
     - Linux: add `export OPENAI_API_KEY=sk-...` to `~/.bashrc`
   - **A model on your own computer** (free, private). Run one of these once from this folder; `--save` remembers it:
     - Ollama: `ollama pull qwen3:8b`, then
       `uv run --directory mcp wow-forever-guide-companion --backend ollama --model qwen3:8b --save`
     - llama.cpp: start `llama-server -m your-model.gguf -c 8192 --jinja`, then
       `uv run --directory mcp wow-forever-guide-companion --backend llamacpp --save`
     - LM Studio or another OpenAI-style server: same, with `--backend local --url http://localhost:1234 --save`

     Add `--test-ai` instead of `--save` to check the connection. Keep the model's program running while you play.
     It shares your graphics card with the game: try about 8B for 12 GB, 4B for 8 GB.
     To go back: `--backend claude --save` (or `openai`).
2. Before you play, start **`Start Companion.cmd`** (Windows), **`Start Companion.command`** (macOS, right-click → Open the
   first time) or **`./start-companion.sh`** (Linux), and leave its window open.
3. In game: `/rob plan`. About 1-3 minutes later the notification says the plan is ready; then `/reload`.

The companion only reads and writes the addon's files. It never touches the game itself.

## 3. Or connect your AI app (talk to it yourself)
The installer printed the exact lines for your computer. They all run the same command: **`uv`** with arguments
**`run --directory <this folder>/mcp wow-forever-guide-mcp`**. Run `Install` again any time to see them.

- **Claude Desktop** (Windows, macOS): Settings → Developer → Edit Config, paste the `mcpServers` line.
- **Claude Code**: paste the `claude mcp add ...` line.
- **Codex CLI**: paste the `[mcp_servers.wow-forever-guide]` block into `~/.codex/config.toml`.
- **Cursor and other MCP apps**: add a stdio server with the same command and arguments.
- **ChatGPT**: it can only connect to servers on the internet, not programs on your computer.
  Use the companion with an OpenAI key instead (section 2).

Example (macOS, package unzipped in Downloads):
```json
{ "mcpServers": { "wow-forever-guide": { "command": "uv",
  "args": ["run", "--directory", "/Users/you/Downloads/RidersOfBrohan/mcp", "wow-forever-guide-mcp"] } } }
```
If WoW is somewhere unusual and the AI can't find your character, set `WOW_FOREVER_DIR` to the game's `_forever_`
folder, or just run the installer once with `--wow` (it remembers).

## 4. Screenshots
On Windows the AI can grab a picture of the WoW window itself. On macOS and Linux, press the game's
screenshot key (Print Screen) and the AI reads the newest picture from the game's Screenshots folder.

## 5. Use it by chatting
1. In game: `/rob sync`. It saves your character and reloads the UI; the game only writes files on reload or logout.
2. In your AI app say: **"plan my session"**. It reads your character, checks real Forever XP, and writes your plan.
3. In game: `/reload`. Follow the arrow.
4. When the plan runs out, the addon tells you. Do `/rob sync` again, ask for a new plan, then `/reload`.

| In game | What it does |
|---|---|
| `/rob` | help |
| `/rob plan` | ask the companion for a new plan (`/reload` when it's ready) |
| `/rob questing on` / `/rob questing off` | off hides the arrow; on re-syncs and finds your place in the plan |
| `/rob quests` | your quest log ranked by XP |
| `/rob cleanup` then `/rob cleanup yes` | drop quests that aren't on your plan |
| `/rob ranks` | put your newest spell ranks on your bars (also happens automatically) |
| `/rob auto on` / `/rob auto off` | quest accept/turn-in, vendor selling, repair (hold Shift at an NPC to do it yourself) |
| `/rob ah` | what's worth posting on the auction house. At the AH a list opens next to the window: click an item and the amount and price are filled in, then you press Create Auction (with TSM, switch to the WoW UI first) |
| `/rob skip`, `/rob next` | skip the current step, repeat the instruction |
| Shift-drag the arrow | move it (`/rob arrow reset` puts it back) |

## What the AI can do (MCP tools)

| Tool | What it does |
|---|---|
| `get_character` | level, XP, rested, zone, quests with XP, professions, bags, spells, talents, recent events, addon errors |
| `get_plan`, `set_plan` | read or write the arrow's plan; you `/reload` after a write |
| `get_quest_xp`, `best_xp_quests` | real Forever quest XP, traced from millions of player sessions |
| `get_prices` | auction prices (needs TradeSkillMaster and its desktop app) |
| `screenshot_game` | a picture of the WoW window only (Windows); on macOS/Linux the newest in-game screenshot |
| `system_info` | which system this is, where WoW is, whether the addons are installed |
| `list_research`, `read_research` | saved Forever leveling routes, quest walkthroughs, class notes |
