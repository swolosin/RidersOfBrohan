# WoW: Forever Guide

An AI leveling coach for **World of Warcraft: Forever**. Works with ChatGPT, Claude, Codex, Cursor and others.

- **An arrow above your character** that leads you step by step through a plan an AI wrote for *your* character.
- **Chores done for you** once you open the NPC window: quest accept and turn-in, selling junk, repairs.
  Your newest spell ranks are also swapped onto your bars.
- **Plans with real Forever data**: quest XP traced from millions of real player sessions, not Classic guesses.
- **A companion app** that writes your next plan by itself when the current one runs out.

It never moves your character, targets, casts, or posts auctions. It stays on the safe side of Blizzard's rules.

## Setup: let your AI do it (easiest)
1. Install [Git](https://git-scm.com/download/win) if you don't have it, then clone this repo, e.g. to `C:\wow-forever-guide`.
2. Open your AI coding app in that folder: ChatGPT/Codex, Claude Code, Cursor, etc.
3. Say: **"Read AGENTS.md and set this up for me."** It installs everything and asks you the few things only you can answer.

## Setup: by hand
Follow [SETUP.md](SETUP.md). It takes about 10 minutes.

## Playing
| In game | |
|---|---|
| `/cg plan` | the companion writes your next plan. You hear a chime after 1-3 minutes, then `/reload` |
| `/cg sync` | save your character so the AI can see it |
| `/cg questing off` / `/cg questing on` | hide the arrow / bring it back (on re-syncs and finds your place) |
| `/cg quests` | your quest log ranked by XP |
| `/cg cleanup` | drop quests that aren't on your plan |
| `/cg auto off` | stop the auto quest/vendor chores (or hold **Shift** at an NPC) |
| `/cg` | all commands |

Before you play, double-click **`Start Companion.cmd`** and leave its window open.
Or skip the companion and ask your AI app **"plan my session"**, then `/reload`.

## Updating
`git pull`, then `powershell -ExecutionPolicy Bypass -File tools\install.ps1`, then restart WoW.
