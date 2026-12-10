# Claude Guide — a leveling & gathering coach for WoW: Forever

An in-game guide for **World of Warcraft: Forever** (client 1.60, `## Interface: 16001`).
It never moves, targets, casts, buys or posts for you. It only does the chores Blizzard allows once *you* open a window (quest dialogs, vendors), like Leatrix Plus and Questie do.

## What it does

| Feature | How |
|---|---|
| **Arrow above your character** | Rotates toward the current goal based on the way you face, shows distance + compass direction, turns green when you face it. Also sets Blizzard's map pin. |
| **Leads you step by step** | Turn in finished quests → work the nearest objective → pick up nearby quests → travel to the next zone on the Forever route. |
| **Chat coaching** | Tells you what to do and what to look for; level-up advice (route step, trainer, dungeons for your level); zone too high/low warnings; bags full; rested XP. |
| **Questie integration** | When Questie (Forever) is loaded, real quest NPC/objective coordinates are used. Its "Set TomTom Target" buttons and ctrl-click on map icons drive this arrow. |
| **Gathering mode** | `/cg herb` or `/cg mine`: best zones for your skill, what to pick, and every node you gather is remembered — later you're led node to node. |
| **Auction advice** | At the AH (or `/cg ah`): what in your bags is worth posting and for how much (Auctionator prices); greys to vendor. |
| **Spell ranks on your bars** | When you learn a new rank, every bar slot holding an older rank is swapped to it (out of combat). `/cg ranks` to run now, `/cg ranks off` to stop. |
| **Quest chores** | When you open a quest NPC: accept (unless Claude's skip list says no; shows the XP), turn in, take the reward when there's no choice; with a choice it names the best vendor value. Hold **Shift** to do it by hand. |
| **Vendor chores** | Opening a vendor sells greys + items Claude's sell plan marks "vendor", then repairs. |
| **Quest XP** | `/cg quests` ranks your log by the XP the game says each quest pays. |
| **Claude Code link** | `/cg sync` saves your state; Claude Code reads it and writes a personalised plan into `Data/ClaudeNotes.lua`, which the arrow walks you through after `/reload`. |

## Commands
```
/cg            help                    /cg next       repeat current instruction
/cg skip       skip goal (5 min)       /cg level      leveling mode
/cg herb       herbalism mode          /cg mine       mining mode
/cg way [zone] x y [title]             /cg clear      drop manual waypoint
/cg route      leveling route          /cg dungeons   dungeons near your level
/cg quests     log ranked by XP        /cg ranks [on|off]  newest spell ranks on bars
/cg auto on|off   all chores  (/cg autoquest|autosell|autorepair on|off)
/cg cleanup [yes]  drop quests not on the plan
/cg ah         sell advice             /cg sync       save state for Claude Code (reloads)
/cg arrow lock|unlock|reset|hide|show|scale <n>
/cg chat on|off   /cg banner on|off   /cg pin on|off   /cg on|off   /cg status
```
Arrow: left-click = repeat, right-click = skip, shift-drag = move.

## Companion app (AI backend) and MCP server
* `Start Companion.cmd` runs `mcp/wowguide_mcp/companion.py`. It watches the save file, and when you
  `/cg plan` or your plan runs out, it has Claude Code (`claude -p`) or the OpenAI API (`OPENAI_API_KEY`)
  write the next plan. It reports through `Data/Companion.lua` and a Windows notification.
* `mcp/` is an MCP server for any AI app (ChatGPT desktop, Claude, Codex, Cursor). See `SETUP.md`.
* `python tools/package.py` builds `dist/WoWForeverGuide.zip` for friends (blank plan, no personal data).

## The Claude Code loop ("Claude watching your game")
WoW addons are sandboxed: no internet, no files except SavedVariables, which the
game writes only on `/reload`, logout or quit. So the loop is:

1. In game: `/cg sync` (saves + reloads, ~3 seconds).
2. In Claude Code: *"check my WoW character and plan my next session"*.
   Claude runs `python tools/read_state.py`, sees level/zone/quests/professions/bags/log,
   and rewrites `ClaudeGuide/Data/ClaudeNotes.lua` with a message, tips and waypoints.
3. In game: `/reload` — the message prints and the arrow follows Claude's waypoints first.

## What it deliberately does NOT do
* **No auto-posting or buying on the AH.** Blizzard requires a real click for each auction post
  (hardware-event protected), and automated selling counts as botting under the ToS.
  You post with Auctionator's one-click Selling tab; this addon tells you what and for how much.
* No movement, targeting or casting, and no reading game memory. Claude can look at the WoW window only when you ask (`tools/screenshot.ps1`).

## Development
```
python tools/make_arrow.py                   # regenerate Media/arrow.tga
C:\Dev\tools\luacheck\luacheck.exe ClaudeGuide   # lint (config: .luacheckrc)
python tests/run_tests.py                    # load the addon in Lua 5.1 against a fake WoW API
powershell -ExecutionPolicy Bypass -File tools\install.ps1   # junction into the game
```
Tests need `pip install lupa`. See `docs/DEVELOPMENT.md` for the addon API notes and
`docs/DATA_SOURCES.md` for where the route data came from.
