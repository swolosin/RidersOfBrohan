# RidersOfBrohan — notes for Claude Code

AI tools: start with AGENTS.md (setup steps and rules for any coding agent); this file adds Claude-specific notes.

WoW: Forever addon (Interface 16001). The addon folder `RidersOfBrohan/` is junctioned into
`C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns\RidersOfBrohan`, so edits are
live after `/reload` in game. Don't touch other addons in that folder (StephenAutoSetup etc. are
managed elsewhere).

## "Check my game / plan my session"
1. Ask the user to type `/rob sync` in game if they haven't (SavedVariables only hit disk on reload/logout).
2. `python tools/read_state.py` (add `--all` for every character + gathered-node counts).
3. Rewrite `RidersOfBrohan/Data/Plan.lua`: bump `updated` (any new string), set `message`,
   `tips`, and an ordered `waypoints` list `{ title=, zone="Exact Zone Name", x=%, y=%, note= }`.
   Only use coordinates you're confident about (Questie data, user-confirmed spots).
4. Tell the user to `/reload`.

## QA loop (user plays, Claude tests)
* `/rob sync` also runs `/rob selftest`; `read_state.py` output includes `selftest` (every client API
  check) and `errors` (captured addon errors with stack traces). Fix those first.
* Screenshots: the user presses Print Screen in game; files land in
  `C:\Program Files (x86)\World of Warcraft\_forever_\Screenshots` — read the newest ones to see the arrow/UI.
* Live look: `powershell -ExecutionPolicy Bypass -File tools\screenshot.ps1` captures ONLY the WoW window
  to `.shots\latest.png` (git-ignored); then Read it. Only when the user asks — other windows on top
  (e.g. Discord) would be captured too, so mention that.
* Never drive the character (no input automation) — account safety.

## Rules
* Allowed automation = what Leatrix/Questie do after the player opens a window: quest accept/turn-in,
  vendor sell/repair; plus out-of-combat action-bar rank swaps. Never: AH posting/buying,
  movement/targeting/casting, anything needing hardware events. Personal addon (user's call), but
  keep the no-botting line.
* Quest XP / levels: `python tools/quest_xp.py <ids>` (QuestieDB Forever traces). Research notes:
  `docs/research/2026-12-09_*`.
* After changes: `uv run --directory mcp python ../tests/run_all.py` (luacheck, lint, all suites) must pass.
* Layout and where new code goes: `docs/ARCHITECTURE.md`.
* Quest locations come from RidersOfBrohan_Data (`Modules/QuestLocations.lua`); Questie is only a fallback,
  read-only and pcall-guarded in `Modules/QuestieBridge.lua`.
