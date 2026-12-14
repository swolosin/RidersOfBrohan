# Riders of Brohan: setup (Windows, macOS, Linux; works with Claude, ChatGPT / Codex, Gemini, Grok, Copilot, Cursor, LM Studio, Ollama and other AI apps)

You get these pieces:
- **RidersOfBrohan**: an addon. It shows an arrow above your character, step-by-step chat guidance and quest XP. It also handles chores: quest accept/turn-in, selling junk, swapping in new spell ranks.
- **RidersOfBrohan_Data**: its quest data (every quest, NPC, trainer, herb/ore spot and recipe for Forever). It replaces Questie: map pins, quest tracker, `/rob find`, `/rob recipes`.
- **An MCP server**: lets your AI app read your character after `/rob sync` and write the plan the arrow follows.

It never presses keys, moves you, targets, casts, or posts auctions.

## 1. Install (Windows, macOS, or Linux)
Close WoW first. Unzip this package anywhere you like (not inside the game folder), then run the installer for your system.
It finds WoW Forever, copies the addons into `Interface/AddOns`, keeps your current plan when you update, then
offers to connect the AI apps it finds on this computer (section 2).

| System | Do this |
|---|---|
| **Windows** | Double-click **`Install.cmd`** |
| **macOS** | Right-click **`Install.command`** → **Open** → **Open** (macOS blocks downloaded scripts on a plain double-click the first time). On macOS Sequoia (15) and later, where right-click → Open no longer offers that: double-click it once, then **System Settings > Privacy & Security > Open Anyway**; or run `bash Install.command` in Terminal from this folder |
| **Linux** (WoW in Lutris, Steam/Proton, Bottles or Wine) | In a terminal: `./install.sh` |

If it can't find WoW it asks for the folder. You can also pass it: `--wow "<your World of Warcraft folder>"`.
Usual places: Windows `C:\Program Files (x86)\World of Warcraft`, macOS `/Applications/World of Warcraft`,
Linux inside your Wine prefix's `drive_c/Program Files (x86)/World of Warcraft`.

The installer needs **uv**, a one-time install that also runs the AI tools. If it's missing, the installer shows the command:
- Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- macOS / Linux (Terminal): `curl -LsSf https://astral.sh/uv/install.sh | sh`

Then fully restart WoW, tick the **Riders of Brohan** addons in the AddOns list, and type `/rob` in game.
Questie is no longer needed (RidersOfBrohan_Data has the quest data). If you keep it, both show map pins.

To update later: close WoW, unzip the new version and run the installer again. It keeps your plan (and
backs it up first, in the folder `--check` shows as the data folder), swaps the new addons in, and
checks your AI apps: any app still pointing at an older copy of this folder, or at a bare `uv`, shows as
**out of date** and the installer offers to update it (or run `--connect <id>` yourself). If you moved
the folder, run the installer from the new place so the apps follow it.

## 2. Connect your AI app (one time)
Use the AI app you already pay for and are signed in to. No API key needed. The installer finds these and
asks before it changes anything; you can also run it yourself any time from this folder:

| | List AI apps and whether they're connected | Connect all of them (or name them, see the id column) | Take it out again |
|---|---|---|---|
| Windows (Command Prompt in this folder) | `Install.cmd --ai` | `Install.cmd --connect all` | `Install.cmd --disconnect all` |
| macOS (Terminal in this folder) | `./Install.command --ai` | `./Install.command --connect all` | `./Install.command --disconnect all` |
| Linux | `./install.sh --ai` | `./install.sh --connect all` | `./install.sh --disconnect all` |

Restart the app afterwards. Connecting also adds a short **skill** (`skills/wow-forever-guide`) to the
apps that read skills (Claude Code, Codex, Gemini CLI, Cursor, Copilot): it tells the AI this is WoW
Forever, where to look things up and how to tell a Forever page from a Classic one. For Claude Desktop or
claude.ai, run the installer with `--skill-zip` and upload `wow-forever-guide-skill.zip` in Settings >
Capabilities > Skills (menu name UNCONFIRMED; it may move).

| App | id | Sign in with | Notes |
|---|---|---|---|
| Claude Desktop | `claude-desktop` | your Claude account | Windows, macOS, Linux |
| Claude Code (terminal, VS Code, JetBrains) | `claude-code` | Claude Pro / Max / Team | connected for all your projects |
| ChatGPT desktop app, Codex CLI, Codex in VS Code | `codex` | Sign in with ChatGPT (your ChatGPT plan) | one shared settings file for all three |
| Gemini CLI | `gemini` | Sign in with Google (free tier, Google AI Pro / Ultra) | |
| Grok Build | `grok` | your Grok subscription (`grok login` once) | Grok Bot is another app: see below |
| Cursor / Grok Build agents window | `cursor` | your Cursor or Grok plan | |
| GitHub Copilot CLI | `copilot` | your Copilot plan | Copilot Chat in VS Code is separate: see below |
| LM Studio | `lmstudio` | nothing, models run on your computer | pick a model that supports tools |

**ChatGPT in a web browser** can't reach programs on your computer, only servers on the internet. Use the
ChatGPT desktop app or Codex instead. (Known OpenAI bug in late 2026: the ChatGPT desktop app may list the
tools but not use them in Chat; Codex works.)

**By hand**, if you'd rather: every app runs the same command, `uv run --quiet --directory <this folder>/mcp
wow-forever-guide-mcp`. `--ai` shows where each app keeps its settings. Example for
Claude Desktop on macOS (Settings, Developer, Edit Config):
```json
{ "mcpServers": { "wow-forever-guide": { "command": "/Users/you/.local/bin/uv",
  "args": ["run", "--quiet", "--directory", "/Users/you/Downloads/RidersOfBrohan/mcp", "wow-forever-guide-mcp"] } } }
```
Use the full path to `uv` (`which uv` on macOS/Linux, `where uv` on Windows): desktop apps don't see your
terminal's PATH. Codex and Grok use TOML instead:
```toml
[mcp_servers.wow-forever-guide]
command = "/Users/you/.local/bin/uv"
args = ["run", "--quiet", "--directory", "/Users/you/Downloads/RidersOfBrohan/mcp", "wow-forever-guide-mcp"]
```
**Copilot Chat in VS Code** doesn't read the Copilot CLI's file. It has its own `mcp.json` with a
top-level `"servers"` key (open it with the command palette: *MCP: Open User Configuration*; command
name UNCONFIRMED). Add:
```json
{ "servers": { "wow-forever-guide": { "type": "stdio", "command": "/Users/you/.local/bin/uv",
  "args": ["run", "--quiet", "--directory", "/Users/you/Downloads/RidersOfBrohan/mcp", "wow-forever-guide-mcp"] } } }
```

If WoW is somewhere unusual and the AI can't find your character, run the installer once with `--wow`
(it remembers), or set `WOW_FOREVER_DIR` to the game's `_forever_` folder.

Then in your AI app say **"plan my session"** (section 5). If something doesn't work, ask it to
"check my Riders of Brohan setup": it calls `system_info`, which shows your system, the WoW folder, the
addons and which AI apps are connected.

### Grok Bot (desktop app)
Grok Bot isn't Grok Build: it can't connect to tools on your PC, but it can run commands there.
`Guide Tool.cmd` (Windows) gives it the same tools as commands.
1. In Grok Bot: Settings > Computer, set **Execution on this computer** to **Ask every time**. Not "Always
   allow": that lets it run anything on your PC without asking.
2. In game: `/rob sync`.
3. Start a chat with this (put in your own folder), and approve the `Guide Tool.cmd` commands:
   > You're my World of Warcraft: Forever guide. Run everything on my own computer, not your cloud computer. Run
   > `& "C:\path\to\RidersOfBrohan\Guide Tool.cmd"` in PowerShell to see your tools, then the same with
   > `answer_context` after it to see my character. Look things up with these tools, not from memory of Classic.
   > What should I do next?

`/rob ask` and `/rob plan` can't reach Grok Bot: the companion needs Grok Build or another app from the table.
UNCONFIRMED: nobody has reported a full session with Grok Bot yet.

## 3. Start the companion (plans without you asking)
The companion is a small program that runs next to the game, like the TSM or Raider.IO desktop apps.
Whenever you sync, it checks your plan. If the plan is finished, outleveled or missing, or you typed
`/rob plan`, it has an AI research and write the next plan. Then it shows a desktop notification, and
you `/reload`.

1. It uses the first of these it finds, signed in with your subscription: **Claude Code**, **Codex**
   (ChatGPT plan), **Gemini CLI**, **Grok Build** (the last three once connected in section 2). To pick
   one, run once from this folder (`--save` remembers it):
   `uv run --directory mcp wow-forever-guide-companion --backend codex --save`
   (`claude`, `codex`, `gemini` or `grok`). Codex, Gemini and Grok are new here: tell us if one misbehaves.
   - **A model on your own computer** (free, private):
     - Ollama: `ollama pull qwen3:8b`, then
       `uv run --directory mcp wow-forever-guide-companion --backend ollama --model qwen3:8b --save`
     - llama.cpp: start `llama-server -m your-model.gguf -c 8192 --jinja`, then
       `uv run --directory mcp wow-forever-guide-companion --backend llamacpp --save`
     - LM Studio or another OpenAI-style server: same, with `--backend local --url http://localhost:1234 --save`

     Add `--test-ai` instead of `--save` to check the connection. Keep the model's program running while you play.
     It shares your graphics card with the game: try about 8B for 12 GB, 4B for 8 GB.
   - **OpenAI API key** (last resort): billed per use by OpenAI, separate from a ChatGPT plan. Set
     `OPENAI_API_KEY` in your environment and use `--backend openai --save`.
2. Before you play, start **`Start Companion.cmd`** (Windows), **`Start Companion.command`** (macOS, right-click → Open the
   first time; on Sequoia and later System Settings > Privacy & Security > Open Anyway, or
   `bash "Start Companion.command"` in Terminal) or **`./start-companion.sh`** (Linux), and leave its window open.
3. In game: `/rob plan`. About 1-3 minutes later the notification says the plan is ready; then `/reload`.

The companion only reads and writes the addon's files. It never touches the game itself.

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
| `/rob`, `/rob help` | the few commands you need, every command |
| `/rob plan` | ask the companion for a new plan (`/reload` when it's ready) |
| `/rob questing on` / `/rob questing off` | off hides the arrow; on re-syncs and finds your place in the plan |
| `/rob quests` | your quest log ranked by XP |
| `/rob cleanup` then `/rob cleanup yes` | drop quests that aren't on your plan |
| `/rob ranks` | put your newest spell ranks on your bars (also happens automatically) |
| `/rob auto on` / `/rob auto off` | quest accept/turn-in, vendor selling, repair (hold Shift at an NPC to do it yourself) |
| `/rob clash` | other addons (Questie, Leatrix Plus, AutoTurnIn...) doing the same chores, and how to switch ours off |
| `/rob ah` | what's worth posting on the auction house. At the AH a list opens next to the window: click an item and the amount and price are filled in, then you press Create Auction (with TSM, switch to the WoW UI first) |
| `/rob skip`, `/rob next` | skip the current step, repeat the instruction |
| `/rob wrong [note]` | the spot is wrong (nobody there, nothing drops): mark it and the arrow moves on (`/rob wrong undo`, `list`, `clear`) |
| Shift-drag the arrow | move it (`/rob arrow reset` puts it back) |

## What the AI can do (MCP tools)

| Tool | What it does |
|---|---|
| `answer_context` | one small call to start: level, zone, quest log with where to go, quests nearby, nearest inn / flight master / repair, best zones, alerts |
| `lookup` | any quest, NPC, item, recipe, zone, dungeon or service by name (typos fine), with the answer's facts in the same call |
| `item_info`, `zone_info` | where an item drops or grows, what uses it, keep or sell; a zone's quests for your level, flight masters, inns |
| `get_character` | level, XP, rested, zone, quests with XP, professions, bags, spells, talents, recent events, addon errors |
| `get_plan`, `set_plan` | read or write the arrow's plan; you `/reload` after a write |
| `get_quest_xp`, `best_xp_quests` | real Forever quest XP, traced from millions of player sessions |
| `get_prices` | auction prices (needs TradeSkillMaster and its desktop app) |
| `screenshot_game` | a picture of the WoW window only (Windows); on macOS/Linux the newest in-game screenshot |
| `system_info` | which system this is, where WoW is, whether the addons are installed, which AI apps are connected |
| `list_research`, `read_research` | saved Forever leveling routes, quest walkthroughs, class notes |
| `search_forever_db` | plain list of name matches with ids in the Forever data (offline) |
| `quest_details`, `quest_spots` | a quest's giver, turn-in, objectives, XP and the camp for your level (`quest_details` takes names too) |
| `everlook_search`, `everlook_query` | EverlookDB's Forever search and lists ("rare trinkets by item level") |
| `quest_locations`, `npc_info`, `item_sources` | where quest NPCs, mobs and drops are (EverlookDB) |
| `source_links` | the Wowhead Forever and EverlookDB pages for an id, to read or cite |
| `how_to_research` | which sources to trust, when to search the web, how to tell a page is about Forever |

The open web (Wowhead comments, guides, hotfix news) comes from your AI app's own web search: Claude,
ChatGPT / Codex, Gemini and Grok have it. Local models don't, so they use the EverlookDB tools.
