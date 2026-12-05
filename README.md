# Claude Guide — a leveling & gathering coach for WoW: Forever

An in-game guide for **World of Warcraft: Forever** (client 1.60, `## Interface: 16001`).
It **never controls your character** — it reads game state and tells you where to go.

## What it does

| Feature | How |
|---|---|
| **Arrow above your character** | Rotates toward the current goal based on the way you face, shows distance + compass direction, turns green when you face it. Also sets Blizzard's map pin. |
| **Leads you step by step** | Turn in finished quests → work the nearest objective → pick up nearby quests → travel to the next zone on the Forever route. |
| **Chat coaching** | Tells you what to do and what to look for; level-up advice (route step, trainer, dungeons for your level); zone too high/low warnings; bags full; rested XP. |
| **Questie integration** | When Questie (Forever) is loaded, real quest NPC/objective coordinates are used. Its "Set TomTom Target" buttons and ctrl-click on map icons drive this arrow. |
| **Gathering mode** | `/cg herb` or `/cg mine`: best zones for your skill, what to pick, and every node you gather is remembered — later you're led node to node. |
| **Auction advice** | At the AH (or `/cg ah`): what in your bags is worth posting and for how much (Auctionator prices); greys to vendor. |
| **Claude Code link** | `/cg sync` saves your state; Claude Code reads it and writes a personalised plan into `Data/ClaudeNotes.lua`, which the arrow walks you through after `/reload`. |

## Commands
```
/cg            help                    /cg next       repeat current instruction
/cg skip       skip goal (5 min)       /cg level      leveling mode
/cg herb       herbalism mode          /cg mine       mining mode
/cg way [zone] x y [title]             /cg clear      drop manual waypoint
/cg route      leveling route          /cg dungeons   dungeons near your level
/cg ah         sell advice             /cg sync       save state for Claude Code (reloads)
/cg arrow lock|unlock|reset|hide|show|scale <n>
/cg chat on|off   /cg banner on|off   /cg pin on|off   /cg on|off   /cg status
```
Arrow: left-click = repeat, right-click = skip, shift-drag = move.

## The Claude Code loop ("Claude watching your game")
WoW addons are sandboxed: no internet, no files except SavedVariables, which the
game writes only on `/reload`, logout or quit. So the loop is:

1. In game: `/cg sync` (saves + reloads, ~3 seconds).
2. In Claude Code: *"check my WoW character and plan my next session"*.
   Claude runs `python tools/read_state.py`, sees level/zone/quests/professions/bags/log,
   and rewrites `ClaudeGuide/Data/ClaudeNotes.lua` with a message, tips and waypoints.
3. In game: `/reload` — the message prints and the arrow follows Claude's waypoints first.

## What it deliberately does NOT do
* **No auto-posting auctions.** Blizzard requires a real click for each auction post
  (hardware-event protected), and automated selling counts as botting under the ToS.
  You post with Auctionator's one-click Selling tab; this addon tells you what and for how much.
* No movement, targeting, casting, or reading game memory / the screen.

## Development
```
python tools/make_arrow.py                   # regenerate Media/arrow.tga
C:\Dev\tools\luacheck\luacheck.exe ClaudeGuide   # lint (config: .luacheckrc)
python tests/run_tests.py                    # load the addon in Lua 5.1 against a fake WoW API
powershell -ExecutionPolicy Bypass -File tools\install.ps1   # junction into the game
```
Tests need `pip install lupa`. See `docs/DEVELOPMENT.md` for the addon API notes and
`docs/DATA_SOURCES.md` for where the route data came from.
