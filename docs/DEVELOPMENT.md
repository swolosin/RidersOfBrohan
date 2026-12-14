# Developing for WoW: Forever — notes

Collected from warcraft.wiki.gg (TOC format, SavedVariables, C_Map / facing / waypoint
API pages, Secure Execution and Tainting, restricted-function category), from reading
the addons already installed on this machine (Questie, Auctionator, ElvUI, Leatrix), and from the
2026-12 code review and 40-addon survey (`docs/research/2026-12-12_code_review_and_addon_survey.md`).

## Client facts
* Folder: `C:\Program Files (x86)\World of Warcraft\_forever_` — product `wowf`, build 1.60.1.
* `## Interface: 16001`. Game type is `camelot` (alias `forever`), mainline family.
  Multi-flavour addons use `[AllowLoadGameType camelot][ExcludeLoadGameType standard, classic]`
  on file lines, or a `AddOnName_Forever.toc`.
* Modern engine API (`C_Map`, `C_QuestLog`, `C_Container`, `C_Timer`...) with Classic content.

## TOC
* `## Category` (localized `## Category-xxXX`, like Questie's) and `## Group` sort the addon list;
  both our TOCs use them so the Data addon sits under the guide.
* File name must match the folder. Files load top to bottom. `## SavedVariables` (account) and
  `## SavedVariablesPerCharacter`. `## OptionalDeps` makes those load first if present.
* `/reload` picks up edited Lua and new TOC lines; renaming/deleting a TOC needs a client restart.

## SavedVariables
* Loaded right before `ADDON_LOADED` fires with your addon name — initialise defaults there.
* Written to disk **only** on `/reload`, logout, disconnect, quit. `PLAYER_LOGOUT` is the last
  chance to change them. Paths:
  `WTF\Account\<ACCOUNT>\SavedVariables\RidersOfBrohan.lua` and
  `WTF\Account\<ACCOUNT>\<Realm>\<Character>\SavedVariables\RidersOfBrohan.lua`.

## Position & direction
* `C_Map.GetBestMapForUnit("player")` → uiMapID. `C_Map.GetPlayerMapPosition(mapID,"player")`
  → vector (0–1). Returns nil inside instances.
* `C_Map.GetWorldPosFromMapPos(mapID, CreateVector2D(x,y))` → continentID, world vector.
  World **X = north**, **Y = west** (yards).
* `GetPlayerFacing()` radians, 0 = north, counter-clockwise; nil in instances.
* Bearing to target CCW from north = `atan2(dWest, dNorth)`; arrow rotation = bearing − facing.
  `Texture:SetRotation()` is CCW-positive, so an up-pointing texture rotates directly.
* `C_Map.SetUserWaypoint(UiMapPoint.CreateFromCoordinates(map,x,y))` +
  `C_SuperTrack.SetSuperTrackedUserWaypoint(true)` = Blizzard's own pin.

## Restrictions (why some features are advice-only)
* **hwevent**: needs a real click/key in the same call stack — e.g. `C_AuctionHouse.PostItem`,
  `PostAuction`, buying, bidding, cancelling, AH searches. Timers can't do it.
* **protected**: insecure (addon) code can't call at all — casting, targeting, movement.
* No network or file I/O from Lua. SavedVariables are the only bridge out.
* Blizzard ToS: automation of gameplay = botting. This addon only displays information.

## Questie internals used (read-only, pcall-guarded)
`QuestieLoader:ImportModule(name)` gives modules:
* `DistanceUtils.GetNearestSpawnForQuest(quest)` → `{x%,y%}, areaId, name, dist`
* `DistanceUtils.GetNearestFinisherOrStarter(quest.Finisher|quest.Starts)`
* `TrackerMapEligibility.RefreshAndGetCapabilities(questId)` → quest object with objectives
* `QuestieDB.GetQuest(id)` (fields `name`, `level`, `requiredLevel`, `Starts`, `Finisher`)
* `ZoneDB:GetUiMapIdByAreaId(areaId)`
* `AvailableQuests.__availableQuests` — set of questIds Questie shows as available
* Public: `Questie.API.isReady`, `RegisterOnReady`, `RegisterForQuestUpdates`.
Questie calls `TomTom:AddWaypoint(uiMapId, x, y, {title=...})` when a global `TomTom` exists —
we provide a stand-in when the real TomTom isn't installed.

## Auctionator API used
`Auctionator.API.v1.GetAuctionPriceByItemLink(callerID, link)`,
`GetAuctionAgeByItemLink(callerID, link)`.

## Tooling
* `tests/check_api.py` checks every global, `C_` function, event and Enum the addon uses against the
  Forever client's own list (`tests/data/forever_api.txt`, refreshed by `tools/update_forever_api.py`
  from Ketho/BlizzardInterfaceResources and Gethe/wow-ui-source, branch `forever`) and rejects
  `Blizzard_Deprecated*` shims.
* `ruff` for the Python (`ruff.toml`; `uv tool install ruff` or `pipx install ruff`); run_all.py runs
  it when it's on PATH, CI always does.
* `luacheck` on PATH (Windows: the standalone luacheck.exe; macOS: `brew install luacheck`;
  Debian/Ubuntu: `apt install lua-check`) — lint, config in `.luacheckrc`. `tests/run_all.py` runs it
  when it finds it and says so when it doesn't.
* CI (`.github/workflows/ci.yml`) runs `tests/run_all.py` on Windows, macOS and Linux for every push and PR.
* `lupa` (pip) — real Lua 5.1 inside Python; used by `tests/run_tests.py` and `tools/read_state.py`.
* Recommended extras: VS Code + "WoW API" extension (Ketho) for autocomplete;
  BugGrabber + BugSack in game to catch Lua errors; `/console scriptErrors 1` to see errors.
* `/dump RidersOfBrohan.Guide.current`, `/rob debug`, `/fstack`, `/etrace` for in-game debugging.
