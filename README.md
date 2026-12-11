# Riders of Brohan

**An AI leveling coach for World of Warcraft: Forever.** An arrow over your head, a plan written for
your character, and an AI that studies how you play and works out the fastest way to 60.

Plug in any AI you like: Claude, ChatGPT/OpenAI, Codex, Cursor, or a model running on your own PC.
Works on **Windows, macOS and Linux**.

> ### The deal
> This is supposed to be **fun**. Use AI with it, on it, to change it, to make it yours.
> Fork it, break it, rebuild it better, and send the good stuff back.
> Every quest you play, every fix you send and every idea you share makes it smarter for the next rider.
> Let's ride this thing into the future together, and have a blast doing it.
>
> No "don't you dare look inside" here. It's GPL-3.0: free to use, study, change and share, forever.
> Your AI is welcome to read every line. That's the point.

---

## What it does

| | |
|---|---|
| **Arrow + plan** | An arrow above your character walks you through your plan step by step: pick up, kill, loot, hand in, travel. Steps finish themselves when the quest says so. |
| **Your AI writes the plan** | Type `/rob sync`. Your AI reads your level, quests, bags, talents and zone, checks real Forever quest data, and writes the fastest next steps. `/reload` and go. |
| **Hands-off companion** | Optional app that runs next to the game. Finish a plan and a fresh one shows up a minute later. |
| **"This quest is right here"** | Off-plan quest nearby? A pop-up says so, with an honest recommendation: worth it for the XP, or skip it. |
| **A map that isn't a mess** | Map modes: **focus** (only your plan), **nearby**, or **all**. Your AI can switch them for you. |
| **Gathering** | Herb and ore hotspots for your skill level on the map; every node you gather is remembered. |
| **Your own quest database** | Every Forever quest, NPC, trainer, vendor, herb and ore spot and recipe, built in. No Questie needed. `/rob find innkeeper`, `/rob recipes`. |
| **Chores, the allowed way** | Once *you* open the window: accept/turn in quests, sell junk, repair, swap new spell ranks onto your bars. Hold Shift to do it yourself. |
| **Interface (optional)** | Unit frames, raid frames, bars, bags, nameplates, chat. Your AI can set it up for your class and role. Stays out of the way if you run ElvUI. |

It never presses keys, moves you, targets, casts, or buys or posts on the auction house. No botting, ever.

## Get started

1. **Download** this repo (green **Code** button → **Download ZIP**, or `git clone`) and unzip it anywhere
   outside the game folder.
2. **Install.** With WoW closed, run `Install.cmd` on Windows, `Install.command` on macOS (right-click → Open
   the first time) or `./install.sh` on Linux. It finds WoW, installs the three addons and shows how to
   connect your AI.
3. **Play.** Start WoW, type `/rob`, then `/rob sync` and ask your AI to *"plan my session"*.

Full steps for every system and AI app: **[SETUP.md](SETUP.md)**.
Want an AI to do the setup for you? Point Codex, Cursor, Claude Code or similar at this repo and say
*"set this up for me"*. **[AGENTS.md](AGENTS.md)** tells it how.

## How it works

```
 You play ──/rob sync──▶ game saves your state ──▶ AI reads it (MCP tools)
    ▲                                                    │
    └──── /reload ◀── arrow follows the new plan ◀── AI writes your plan
```

- **Three addons:** `RidersOfBrohan` (guide), `RidersOfBrohan_Data` (Forever quest data), `RidersOfBrohan_UI`
  (interface, optional).
- **MCP server** (`mcp/`): the bridge any MCP-capable AI uses to read your character and write your plan:
  quest data, XP, NPC services, profession plans, gathering spots, map focus, UI setup.
- **Companion** (`Start Companion`): runs the AI in the background with Claude Code or an OpenAI key.

WoW addons can't touch the internet, so the game and the AI only talk through saved files. That's
Blizzard's design, and it keeps your account safe.

## Commands

| Command | What it does |
|---|---|
| `/rob` | help |
| `/rob sync` | save your state for your AI (reloads UI) |
| `/rob plan` | ask the companion for a new plan (`/reload` when ready) |
| `/rob ask <question>` | ask your AI; the answer appears after the next `/reload` |
| `/rob next`, `/rob skip` | repeat the current step, skip it for 5 minutes |
| `/rob map focus\|nearby\|all` | how busy the map is |
| `/rob map herbs on\|off`, `/rob popups on\|off` | gathering layer, off-plan quest pop-ups |
| `/rob find <what>` | nearest trainer, vendor, flight master, innkeeper... |
| `/rob recipes [profession]` | what to craft next, reagents, where to learn it |
| `/rob quests` | your quest log ranked by XP |
| `/rob cleanup` / `/rob cleanup yes` | list / abandon quests that aren't on your plan |
| `/rob herb`, `/rob mine` | gathering mode |
| `/rob way [zone] x y`, `/rob clear` | point the arrow anywhere, clear it |
| `/rob ranks`, `/rob bars` | newest spell ranks on your bars, preview the AI's bar plan |
| `/rob route`, `/rob dungeons` | leveling route and dungeons for your level |
| `/rob ah` | what's worth selling |
| `/rob selftest` | check everything works |
| `/robui` | interface settings; `/robui setup` previews your AI's UI setup, `/robui move` moves frames |

## Make it better

Seriously: use AI to hack on this. Open the repo in your favorite AI coding tool and go.
**[CONTRIBUTING.md](CONTRIBUTING.md)** has the (short) ground rules, and
**[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** explains how the pieces fit.

```
uv run --directory mcp python ../tests/run_all.py     # all checks: lint + every test suite
```

## Credits

Quest, NPC, item and recipe data comes from **[EverlookDB](https://everlookdb.com)**, which combines the
WoW Forever client and Blizzard's Game Data API, EG Link (CC BY 4.0), classic-db / CMaNGOS (GPL-3.0),
AllTheThings (MIT) and its players' sightings. See [RidersOfBrohan_Data/NOTICE.md](RidersOfBrohan_Data/NOTICE.md).

Fan project; not affiliated with Blizzard Entertainment. World of Warcraft is a trademark of Blizzard
Entertainment, Inc.

## License

[GPL-3.0](LICENSE). Free to use, study, change and share, as long as what you share stays free too.
