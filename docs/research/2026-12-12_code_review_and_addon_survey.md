# Code review and addon survey (2026-12-12)

Why the code is written the way it is, what we checked it against, and what changed. Read this
before restructuring anything.

## Languages: why Lua and Python, and nothing else

* **In game: Lua 5.1, no choice.** WoW runs addons in its own sandboxed Lua 5.1 interpreter
  (Blizzard's build, with `bit`, `strsplit`, `C_*` namespaces and no `io`/`os`/`require`/network).
  Every addon in the survey below is Lua plus TOC (and some XML). There is no compile step and no
  other language the client will load. Lua being "old" is not a problem to solve: it is the
  platform. What matters is writing it the way the modern client expects (below).
* **Out of game: Python 3.11+.** The MCP server, the companion, the installer and the tools are
  Python because the MCP SDK is first-class there, `uv` makes it one command on Windows, macOS
  and Linux with no global installs, and the standard library covers the installer (it needs no
  packages, so it runs before anything is set up). Other popular choices (Node for MCP servers,
  Go/Rust desktop apps like WowUp/CurseForge) would add a second toolchain for no gain.
* **Shell glue only as launchers:** `Install.cmd` / `Start Companion.cmd` (Windows),
  `Install.command` / `Start Companion.command` (macOS double-click), `install.sh` /
  `start-companion.sh` (Linux). Each is a few lines that find `uv` or Python and call the Python
  entry point; all logic is in Python so it behaves the same everywhere.

## What the modern client expects from Lua (sources)

Forever is a retail 12.1.x engine with Classic content (`## Interface: 16001`):

* Legacy globals are gone; use the `C_` namespaces (`C_AddOns`, `C_Item`, `C_Spell`, `C_QuestLog`,
  `C_SkillInfo`, `C_Reputation`, `C_ActionBar`, `C_UI.Reload`, `C_VoiceChat.SpeakText`).
* `Blizzard_Deprecated*` files define shims that exist only while the `loadDeprecationFallbacks`
  CVar is on and are announced for removal. We must not call any of them.
* Secret values: health, auras and cooldowns can be unreadable to addon logic; no combat log.
* GUIDs are obfuscated on Forever; read the NPC id from field 6.
* Localized clients: never match English strings from the game. Build patterns from GlobalStrings
  (`LOOT_ITEM_*`), key data by ids (`ns.ZoneIDs`, `Map.Key`, race tokens, profession skillIDs).

Sources: Blizzard's UI add-on development policy and the "combat philosophy and addon
disarmament" article; Gethe/wow-ui-source (branch `forever`); Ketho/BlizzardInterfaceResources
(branch `forever`: GlobalAPI, Events, Frames, LuaEnum); ericosg/wow-forever-addons (kb notes on
Forever specifics); warcraft.wiki.gg TOC format. Full link list: `2026-12-09_forever_addon_dev_rules.md`.

**Enforced by a test:** `tools/update_forever_api.py` stores the client's name list in
`tests/data/forever_api.txt`; `tests/check_api.py` fails if the addon touches any global, `C_`
function, event or Enum that doesn't exist on Forever or is a deprecated shim.

## Survey: what popular addons do in their repos

Looked at the repos of 40 widely used addons that load on Forever or Classic (Questie, DBM, Details,
BugSack/BugGrabber, Auctionator, Bartender4, Dominos, Baganator, Syndicator, Platynator, Bagnon,
BetterBags, Plater, ElvUI, Grid2, ThreatClassic2, GTFO, TellMeWhen, Mapster, Guidelime,
AtlasLootClassic, Immersion, DynamicCam, ItemRack, GatherMate2, HandyNotes, SilverDragon, Myslot,
Capping, BigWigs, BasicMinimap, Clique, WeakAuras, TomTom, RXPGuides, RealUI,
AdvancedInterfaceOptions, tullaCTC). Common patterns and what we took:

| Pattern | Who | Us |
|---|---|---|
| `.luacheckrc` with the WoW globals they use, run in CI | Questie, DBM, BigWigs, most | yes, pruned to names that exist (`tests/check_api.py` backs it) |
| `.pkgmeta` + BigWigs packager GitHub Action for CurseForge/Wago zips | BigWigs, BasicMinimap, many | not yet: `tools/package.py` builds the zip; see DISTRIBUTION.md |
| One TOC per flavor (`_Vanilla`, `_Mists`, `_Forever`) or a comma list in `## Interface` | Questie, Details, BetterBags | single `16001` TOC: we only target Forever |
| Localized `## Notes-xxXX` / `## Category-xxXX` | Questie, Mapster | Category localized like Questie's; `## Group` ties the Data addon to the main one |
| `## IconTexture`, `## AddonCompartmentFunc` | Questie, Details, BigWigs, Myslot | yes |
| Locale tables (`Locale/enUS.lua` ...) | Mapster, DBM, most big addons | no: UI is English; we avoid matching game text instead (see above) |
| `.luarc.json` (LuaLS), `stylua.toml` | WeakAuras, AdvancedInterfaceOptions | not added: luacheck + our lint cover what we need; revisit if more people contribute |
| busted unit tests | BetterBags | we run our own Lua tests through lupa (`tests/run_tests.py`) |

## Python and shell review

* `ruff.toml` + a `ruff` step in `tests/run_all.py` and CI: errors, imports, bugbear, blind
  excepts (each one now says why it is safe), pyupgrade, simplify, explicit `check=` on every
  `subprocess.run`, explicit UTF-8 on every file read (Windows defaults to cp1252).
* Launchers: `Install.cmd` prefers `uv`, then `py -3` (3.11+), never bare `python` (on Windows that
  can be the Microsoft Store placeholder); every launcher keeps the exit code and only waits for
  Enter when it has a console. `tools/install.ps1` removed (it only linked one addon; `install.py
  --link` does both).
* `shellcheck` could not be installed in the review environment; the shell scripts were checked by
  hand and with `bash -n`.

## Line endings and file names

`.gitattributes` stores everything with LF and checks `.cmd` files out with CRLF (batch files with
LF can mis-parse labels). File-name case must match the TOC exactly (Mac/Linux are case-sensitive);
`tests/lint.py` enforces both.
