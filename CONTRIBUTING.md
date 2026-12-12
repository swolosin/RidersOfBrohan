# Contributing to Riders of Brohan

**This is supposed to be fun.** We want your help, your ideas and your AI's help too.

Use AI however you like: to learn the code, change it, write features, find bugs, rewrite whole
modules. Read every line, take it apart, rebuild it. That's what an open project is for. Point your
AI at [AGENTS.md](AGENTS.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and it'll know its way around.

Every rider who plays, reports a wrong quest location, suggests a better route or sends a fix makes
this better for everyone after them. Let's build the best leveling companion WoW has ever had,
together.

## The few ground rules

1. **No botting.** Nothing that presses keys, moves, targets, casts, or buys or posts on the auction
   house for the player. That gets people banned, and it isn't the game.
2. **Forever, not Classic.** WoW: Forever changed quests, XP, recipes and items. Check facts against
   Forever data (the MCP tools, `RidersOfBrohan_Data`), not memory of Classic or retail.
3. **Every platform, every AI.** It has to work on Windows, macOS and Linux. OS paths only through
   `mcp/wowguide_mcp/wowpaths.py` (game) and `mcp/wowguide_mcp/clients.py` (AI apps). AI apps connect
   with the user's own sign-in; no feature should need an API key when the app's subscription works.
4. **Keep it green.** `uv run --directory mcp python ../tests/run_all.py` must say "All checks passed."
5. **Be kind.** We're all here to have a good time.

## Sending changes

Fork, branch, commit, open a pull request. Say what you changed and how you tried it. Found a bug
or have an idea? Open an issue. "The arrow sent me into a lake" is a perfectly good bug report.

By contributing you agree your work is shared under the project's [GPL-3.0](LICENSE) license, the
same freedom everyone else gave you.
