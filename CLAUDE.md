# ClaudeGuide — notes for Claude Code

WoW: Forever addon (Interface 16001). The addon folder `ClaudeGuide/` is junctioned into
`C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns\ClaudeGuide`, so edits are
live after `/reload` in game. Don't touch other addons in that folder (StephenAutoSetup etc. are
managed elsewhere).

## "Check my game / plan my session"
1. Ask the user to type `/cg sync` in game if they haven't (SavedVariables only hit disk on reload/logout).
2. `python tools/read_state.py` (add `--all` for every character + gathered-node counts).
3. Rewrite `ClaudeGuide/Data/ClaudeNotes.lua`: bump `updated` (any new string), set `message`,
   `tips`, and an ordered `waypoints` list `{ title=, zone="Exact Zone Name", x=%, y=%, note= }`.
   Only use coordinates you're confident about (Questie data, user-confirmed spots).
4. Tell the user to `/reload`.

## Rules
* The addon must only display information. Never add automation: no auto-posting auctions,
  no movement/targeting/casting, nothing that needs hardware events.
* Run `C:\Dev\tools\luacheck\luacheck.exe ClaudeGuide` and `python tests/run_tests.py` after changes.
* Questie internals are accessed read-only and pcall-guarded in `Modules/QuestieBridge.lua`.
