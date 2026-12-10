# WoW Forever addon development: rules, API, best practices (researched 2026-12-09)

Client: WoW Forever 1.60.1 (live builds 71091 to 71309), TOC interface 16001, game type `camelot` (alias `forever`).

## Source quality
- **Official Blizzard:** the UI Add-On Development Policy (forum post, 2009 text, reposted 2018). Midnight combat-addon news posts.
  Forever has no addon post of its own. A Blizzard rep said in the WoWUIDev Discord (Sep 15, 2026) that Midnight's restrictions apply.
- **Best technical sources:** the Gethe/wow-ui-source mirror (branch `forever`) and Blizzard's generated API docs (`/api`, `Blizzard_APIDocumentation`).
  Also ericosg/wow-forever-addons `kb/` (observed in game) and warcraft.wiki.gg `Patch_1.60.1/API_changes`.
- **Fan sites** (wowforevertierlist, wowforeverguides, wowforeveraddons, classicwowforever, wofwforever, kami-labs) are secondhand and often beta-era. They disagree on details; see the bottom section.

## Blizzard's policy (all 8 rules apply to us)
1. Free. No premium versions and no charging for downloads or services.
2. Code fully visible, not obfuscated.
3. Must not harm realms or other players: no chat spam, no excessive disk loads, no frame-rate drops.
4. No advertisements.
5. No in-game donation requests.
6. Content within the game's T age rating.
7. Must follow the ToU and EULA. Automation that plays the game (botting) breaks these.
8. Blizzard may disable any addon functionality at its discretion.

Contact: WoWUI@blizzard.com.

Stated design intent (Midnight, applied to Forever): addons may **display** information but must not **automate combat decisions**.
Restyling the UI is fine.

## The API is modern retail, not Classic
Forever is retail 12.1.5 plus Classic content. Write it as a Midnight-era retail addon, then subtract retail-only systems.
Never start from Classic Era idioms.

**Removed globals and their replacements:**

| Area | Removed globals | Use instead |
|---|---|---|
| Spells | `GetSpellInfo` | `C_Spell.*` (returns a table) |
| Items | `GetItemInfo` | `C_Item.*` (nil until cached: call `RequestLoadItemDataByID`, wait for `ITEM_DATA_LOAD_RESULT`) |
| Auras | `UnitAura`, `UnitBuff`, `UnitDebuff` | `C_UnitAuras.*` |
| Addons | `GetAddOnMetadata`, `IsAddOnLoaded` | `C_AddOns.*` |
| Containers | `GetContainerItemInfo` | `C_Container.*` |
| Quest log | `GetNumQuestLogEntries`, `GetQuestLogTitle` | `C_QuestLog.*` |
| Talents | `GetTalentInfo`, `GetNumTalentTabs` | `C_ClassTalents.GetActiveConfigID()`, then `C_Traits.GetConfigInfo` / `GetTreeNodes` / `GetNodeInfo` / `GetEntryInfo` / `GetDefinitionInfo` (`Enum.TraitConfigType.CamelotCombat` = 4) |
| Skills | `GetNumSkillLines`, `GetSkillLineInfo` | `C_SkillInfo.*` (lists each profession twice) |
| Spellbook | `GetSpellBookItemInfo`, `GetNumSpellTabs` | `C_SpellBook.*` |
| Auction house | old browse API | retail `C_AuctionHouse.*`: commodities vs items, throttled search queue |
| Chat | `SendAddonMessage` | `C_ChatInfo.*` |

**Also missing:** `GetMouseFocus` (use `GetMouseFoci`), `EasyMenu`, `InterfaceOptions_AddCategory` (use the Settings API / MenuUtil), `CombatLogGetCurrentEventInfo`.

**Namespaces are a trap.** Retail namespaces such as `C_Housing` and `C_Garrison` still exist even though their UI doesn't load.
Detect by rule instead: `C_GameRules.IsGameRuleActive`, `GetForeverExperiencePreset`, `WOW_PROJECT_ID == WOW_PROJECT_CAMELOT` (18), or interface 16000-19999.

**Realm:** `GetRealmName()` returns `""`. Key data by GUID.

**SavedVariables:**
- Written only on /reload or logout.
- On a real quit, `PLAYER_LOGOUT` fires after the client has left the world, so `GetMoney()` and `UnitXP` return 0. Collect while playing. (We hit this; fixed 2026-12-06.)
- A new file in the TOC needs a full client restart.

## Secret values (Midnight restrictions, active on Forever)
- **What a secret allows:** store it, pass it, `string.format` it, and hand it to display widgets such as `StatusBar:SetValue` and `FontString:SetText`.
- **What errors:** arithmetic, comparison, `#`, using it as a table key, indexing, `if secretBool`.
- **The guard:**

  ```lua
  if issecretvalue and issecretvalue(v) then -- display only
  else -- logic
  end
  ```
- **Observed in the open world:**
  - Player `UnitHealth` and `UnitPower` are always secret.
  - Auras, cooldowns and stats are secret in combat; `C_UnitAuras.GetAuraDataByIndex` errors in combat.
  - `UnitName`, `UnitGUID` and `UnitLevel` stay readable.
- **The combat log is restricted at all times.** Use `UNIT_SPELLCAST_*`, `UNIT_AURA`, `PLAYER_REGEN_*` instead.
- **Inside instances:** chat reaching addons is secret, and addons may not send addon or chat messages (`C_ChatInfo.InChatMessagingLockdown()`).
- **Restriction state:** `C_RestrictedActions.IsAddOnRestrictionActive(Enum.AddOnRestrictionType.X)`, event `ADDON_RESTRICTION_STATE_CHANGED`.

## Protected / hardware-event actions
- Same rules as retail: no `Show`/`Hide`/`SetPoint`/`SetAttribute` on secure frames in combat. Defer to `PLAYER_REGEN_ENABLED`. `pcall` does not unblock a protected call.
- **Reported protected:**
  - `C_SuperTrack.SetSuperTrackedUserWaypoint`: use `C_Map.SetUserWaypoint(UiMapPoint)` only.
  - `ChatFrame_OpenChat`
  - `PlaySoundFile` on interface sounds: use `PlaySound(SOUNDKIT)`.
  - Secure attributes on Blizzard frames.
- **Blocked calls** show "Interface action failed because of an AddOn" and raise the `ADDON_ACTION_BLOCKED` / `ADDON_ACTION_FORBIDDEN` events. The client offers to disable the addon.
- **AH posting, buying, targeting and movement** need a hardware click. Automating them breaks the ToU. **Quest abandon:** `C_QuestLog.SetAbandonQuest` / `AbandonQuest` from a slash command worked for us (2026-12-07).

## TOC
- **Interface line:** `## Interface: 16001`. Multi-value lists are allowed.
- **Forever-only file names:** `Addon_Camelot.toc`, `Addon_Forever.toc`, or `Addon_Mainline.toc` (also loads). `_Classic.toc` does NOT load.
- **Forever-only gating:** `## AllowLoadGameType: forever` (Blizzard's own TOCs use `camelot`) plus `## ExcludeLoadGameType: standard, classic`.
- **Confirmed directives:** `IconTexture`, `IconAtlas`, `Category`, `Group`, `AddonCompartmentFunc` (must be a real global), `AddonCompartmentFuncOnEnter`/`OnLeave`, `LoadSavedVariablesFirst`, `Dependencies`, `OptionalDeps`, `LoadOnDemand`, `DefaultState`.
- **Encoding:** UTF-8 without BOM. The TOC name must match the folder name.

## Tooling and debugging
- `/console scriptErrors 1`, `/fstack`, `/etrace`, `/tinspect`, `/dump`, `/api search <x>`
- `/console taintLog 1`: writes `_forever_\Logs\taint.log`; resets on client restart.
- BugGrabber/BugSack (TOC 16001): errors saved to `!BugGrabber.lua` in SavedVariables.
- Blizzard source of truth: Gethe/wow-ui-source branch `forever` (Forever code lives in `Camelot/` subfolders), and Ketho/BlizzardInterfaceResources branch `forever`.
- `/apiexport` (Atraeau tooling) dumps the client's API docs to SavedVariables.
- Lint: luacheck `std = lua51` with a generated globals list. NumyAddon/FramexmlAnnotations (branch `forever`) has the Forever annotations.

## Disagreements between sources (unresolved)
- **Concatenating secrets:** allowed (two sources) vs errors (one source).
- **`UnitHealthMax`:** never secret for player units vs secret when restricted.
- **Combat log:** removed vs restricted and erroring on registration.
- **`C_ClassTalents`:** observed working (ericosg essentials, build 71139) vs unconfirmed (its platform summary).
- **Auto raid-marking:** refused vs no statement found. We don't do it either way.

## Sources
- https://us.forums.blizzard.com/en/wow/t/ui-add-on-development-policy/24534
- https://news.blizzard.com/en-us/article/24246290/combat-philosophy-and-addon-disarmament-in-midnight
- https://github.com/ericosg/wow-forever-addons (kb/01-forever-essentials.md, kb/research/forever-platform.md, kb/research/tooling-and-debugging.md)
- https://github.com/Atraeau/WoW-Addons
- https://wowforevertierlist.com/addons/restrictions
- https://wowforeveraddons.com/articles/wow-forever-addon-api
- https://wowforeverguides.com/addons/api-cheatsheet
- https://classicwowforever.com/guides/wow-forever-addons-api-compatibility/
- https://kami-labs.fr/en/wow-classic/wow-forever-addons-restreints-comme-sur-midnight/
- https://wofwforever.com/en/guides/wow-forever-addons-guide/
- https://github.com/McTalian-WoW-Addons/RPGLootFeed/pull/617
