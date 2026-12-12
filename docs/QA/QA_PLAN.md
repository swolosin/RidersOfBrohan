# QA plan

How Riders of Brohan is tested, from a change on a laptop to a release a player installs. Written so
a person or a coding agent (Claude Code, Codex...) can pick it up cold and run it.

The addon runs inside a game we can't drive from a script. Blizzard's client has no test mode for
addons, and automating the character would break the no-botting rule. So the QA cycle has two halves:

1. **Off-game checks**, automatic, on every push: everything that can be proved without the client.
2. **In-game checks**, by a person playing, guided by `IN_GAME_TEST_PLAN.md`: everything that needs
   the real client, the real map and real mobs. Results come back to the repo as a short file.

## The levels

| Level | What it proves | How | When |
|---|---|---|---|
| 1. Static | Lua compiles; no leaked globals; luacheck clean; Python compiles, no unused imports; TOC entries and texture paths match file names exactly (case matters on macOS/Linux); addon files are UTF-8, no BOM, LF; both TOCs on the same Interface number; no drive-letter paths outside `wowpaths.py` | `tests/lint.py`, luacheck | every run |
| 2. Logic | Pure Lua functions do what the guide promises: routing, level fit, batching, quest kinds, Judge verdicts, camping, profession and class advice, plan handling | `tests/run_tests.py` (stubbed client in `tests/wow_stub.lua`) | every run |
| 3. Data | The baked data answers real questions correctly: Westfall Stew at 13 goes to an at-level mob, the camping unlock quest per race, follow-ups that return to the same place, zone picks per faction | `tests/run_db_tests.py` | every run |
| 4. Companion and AI | MCP tools exist and return the right shape; the local-AI brief carries mob levels, quest kinds and same-place groups; installer and paths on every OS; data coverage does not drop | `tests/run_mcp_tests.py` | every run |
| 4b. One session | Every feature together as one player: a fresh character's first login to level 10, every `/rob` command, `/rob off`, `/reload`s; no errors, no repeated lines, silence while off, valid arrow targets, SavedVariables round-trip and readable by the MCP | `tests/run_e2e.py` (`--transcript` shows what the player saw) | every run |
| 5. Platforms | Levels 1-4 on Windows, macOS and Linux | `.github/workflows/ci.yml` | every push and PR |
| 6. Coverage and route | How much of 1-60 the data can guide, per faction, level band and class; whether a simulated player of 8 race/class starts reaches 60 by questing, how often it crosses seas, grinds or meets camps above its level | `tools/coverage_report.py` -> `data-coverage.md`, `tools/route_sim.py` -> `route-simulation.md` | after every re-bake or routing change |
| 7. In game | The client APIs behave as we assume; the arrow and coaching are right in the world | `IN_GAME_TEST_PLAN.md`, `/rob selftest`, `/rob sync` | before a release, after a client patch, after a re-bake |

One command runs levels 1-4 locally:

```
uv run --directory mcp python ../tests/run_all.py
```

It must end with "All checks passed." before anything is committed (AGENTS.md says so too).

## Entry and exit

**Before in-game testing starts:** CI is green on all three systems for the commit under test, and
the coverage report has been regenerated if the data changed.

**A release is ready when:**
- CI is green on Windows, macOS and Linux.
- The in-game plan's **smoke** section passed on at least one Windows and one macOS machine.
- Every section marked **release** in the in-game plan passed on at least one machine, for both
  factions where the section says so.
- No open bug of severity 1 or 2 (below).
- Anything marked UNCONFIRMED that the tester checked has been updated in code and docs.

## Severity

1. Breaks the game or the account: Lua error on login, taint that blocks a Blizzard frame in combat,
   anything that acts for the player (that's a bug and a rule break).
2. Sends the player the wrong way: arrow to a place 5+ levels too high, a quest that can't be done
   there, a turn-in the route never reaches, wrong faction.
3. Wrong advice that costs time: a missed batch, a stale profession tip, wrong mob level.
4. Wording, layout, a tip that repeats.

## Where results go

Each in-game session ends with a file in `docs/QA/results/`, named
`YYYY-MM-DD_<os>_<faction>-<class>-<level>.md`, from the template in `docs/QA/results/TEMPLATE.md`.
Claude Code reads these with the saved state (`python -I tools/read_state.py`, which includes the
`/rob selftest` report and captured Lua errors) and turns failures into fixes and tests.

## What can't be tested off-game, and why it's in the in-game plan

- Secret values and restricted APIs in combat (Midnight API rules on Forever).
- Whether `GetSkillLineInfo` or `GetProfessions` is the profession API on this client.
- Real mob levels on Forever (our levels are Classic-derived where EverlookDB had none).
- Camping objects, buffs, the shared cooldown, the Camp Tent's rested top-up.
- Profession rank caps and trainer levels (Classic numbers, unconfirmed for Forever).
- Map scale: distances in yards for batching (`Guide.BATCH_GIVER`, `Guide.BATCH_TRIP`).
- Installing from the launchers on a real Mac (Gatekeeper) and a real Windows PC.

## When to run what

- **Any change:** `run_all.py`.
- **Routing change (API.lua BestSpot, LevelFit, ZoneOverview, Opportunity):** also `tools/route_sim.py`;
  compare the new `route-simulation.md` with the last one before committing.
- **Data re-bake (`tools/bake_db.py`):** `tools/import_questie_drops.py`, `run_all.py`, then
  `tools/coverage_report.py` and `tools/route_sim.py`, then the
  in-game sections "Mob levels" and "Routing" on one character.
- **Client patch (new build number):** the in-game smoke section and `/rob selftest` on Windows and
  macOS. Update `docs/research/` if an API changed.
- **Release:** the whole in-game plan's release sections.
