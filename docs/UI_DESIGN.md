# Our UI suite: a cleaner, modern ElvUI replacement for WoW Forever

Status: design, 2026-12-11. Based on a full read of the local ElvUI v16.01 (Forever build), notes in
`docs/research/elvui_*.md`. ElvUI's license forbids publishing its code, so this is written from
scratch; we reuse only permissively licensed libraries (oUF: MIT, LibActionButton-1.0: BSD-style,
LibSharedMedia: LGPL, LibCustomGlow: MIT, LibDispel: MIT; attribution in our NOTICE file).
LuckyoneUI was not used (its license forbids AI processing); role presets here are our own.

## 1. Goals

1. **Looks**: ElvUI's clean, flat, pixel-perfect style, a little more modern: soft 1px borders,
   generous spacing, one accent colour, readable fonts, no Blizzard art.
2. **Set up by the AI, not by hand**: the player's AI picks the layout, sizes and options from
   their class, role, screen and preferences. The player previews and applies with one click.
3. **Small and calm settings**: a curated "basic" page per module plus an "advanced" drawer.
   No walls of sliders.
4. **Forever-native**: written only for Forever's client (1.60.x, modern API + Midnight-era
   combat restrictions). No multi-flavour branching.
5. **Part of one addon family** with the quest guide (shared data, shared settings, one AI).
6. **Robust in combat**: never errors on secret values, never taints Blizzard's secure frames.

## 2. Hard rules of the Forever client (learned from ElvUI + Blizzard notes)

### Secret values (combat restrictions are ON in Forever)
In restricted states (combat, encounters, dungeons/raids, PvP) many APIs return *secret*
values: health, power, auras, cast info, unit identity of non-players, cooldowns, threat values.
Tainted (addon) code may **store and pass** them but may not do maths, comparisons, `#`, table
keys or branching on them.

Our one rule: **feed secrets to widgets, never to Lua logic.** Allowed tools:

| Need | Secret-safe way |
|---|---|
| Health/power bar | `SetMinMaxValues(UnitHealthMax)`, `SetValue(UnitHealth, Enum.StatusBarInterpolation.ExponentialEaseOut)` |
| Bar colour by % | `C_CurveUtil.CreateColorCurve()` + `UnitHealthPercent(unit, true, curve)` returns a colour |
| Percent text | `UnitHealthPercent(unit, true, CurveConstants.ScaleTo100)` with `%d` |
| Missing/absorb text | `UnitHealthMissing`, `UnitGetTotalAbsorbs` + `C_StringUtil.TruncateWhenZero` |
| Prefix/suffix | `C_StringUtil.WrapString(text, prefix, suffix)` |
| Short numbers | `AbbreviateNumbers(v, CreateAbbreviateConfig(...))` |
| Heal prediction | `CreateUnitHealPredictionCalculator()` + `UnitGetDetailedHealPrediction` |
| Cast bar | `UnitCastingDuration`/`UnitChannelDuration` → `bar:SetTimerDuration(...)` |
| Non-interruptible | pre-tinted shield texture + `SetAlphaFromBoolean(notInterruptible, a, 0)` |
| Range fade | `frame:SetAlphaFromBoolean(UnitInRange(unit), 1, 0.4)` |
| Cooldowns | `cooldown:SetCooldownFromDurationObject(C_ActionBar.GetActionCooldownDuration(slot))` |
| Desaturate on CD | `duration:EvaluateRemainingDuration(stepCurve)` → `SetDesaturation` |
| Auras | Blizzard **AuraContainer** widget (below); never read aura fields |
| Dispel colour | `C_UnitAuras.GetAuraDispelTypeColor(unit, id, stepCurve)` |
| Class colour | `C_ClassColor.GetClassColor(token)` (accepts secret token) |
| Guard for logic | `issecretvalue` / `canaccessvalue` before any Lua comparison |

Testing restricted mode out of combat: CVars `addonCombatRestrictionsForced` (and the Encounter,
ChallengeMode, PvPMatch, Map, Chat variants). Query with
`C_RestrictedActions.GetAddOnRestrictionState(Enum.AddOnRestrictionType.X)`.

### Taint and secure frames
- Never replace Blizzard functions; only `hooksecurefunc` / `HookScript`.
- Secure frames (action buttons, unit buttons, group headers) are created and re-configured
  **out of combat only**. One queue of deferred secure operations, flushed on
  `PLAYER_REGEN_ENABLED`.
- Hide Blizzard frames by reparenting to a hidden frame + `UnregisterAllEvents`; use alpha 0 /
  scale 0.00001 where Blizzard later calls `SetShown`.
- Our own static popup; `SetCVar` only when the value differs; warn if `taintLog` is on.

### Forever quirks (one compat file: `Core/Forever.lua`)
- Player names are "First Last" (`UnitNameUnmodified` / `UnitName` returns first, last);
  realm names/IDs come back empty. Profile keys use "First Last".
- Bank = base bank + 8 bags: containers 6..14 (`CharacterBankTab_1..9`); bag slots live in
  `Enum.BagIndex.Characterbanktab` (slot 1 = base bank); `C_Bank.FetchNumPurchasedBankTabs`.
- Most core Blizzard panels load from `Blizzard_UIPanels_Game` (skin on ADDON_LOADED).
- Character frame is two-pane with side tabs; own talent frame (PlayerSpells) with dual spec;
  professions book with side tabs; item icons have a mask to remove before cropping.
- Minimap extras to hide: `MinimapCluster.DielFrame`, `MinimapCompassTextureUnderlay`.
- Keep `PLAYER_ENTERING_WORLD` on `ActionBarButtonEventsFrame` (gamepad pet button errors otherwise);
  don't build our bars if the gamepad UI is active; reload on `INPUT_DEVICE_INTERFACE_TRANSITION`.
- Paging: Priest `[form:1] 7` (Shadowform); Warrior `[bonusbar:1] 7; [bonusbar:2] 8; [bonusbar:3] 9`;
  Druid `[bonusbar:1,nostealth] 7; [bonusbar:1,stealth] 8; [bonusbar:3] 9; [bonusbar:2] 10; [bonusbar:4] 10`;
  Rogue `[bonusbar:1] 7`.
- Nameplate clicks: `nameplate:ClearAllHitTestPoints(); nameplate:SetAllHitTestPoints(ourFrame)`;
  click-through via `C_NamePlateManager.SetNamePlateHitTestInsets`; `C_NamePlate.SetNamePlateSize`
  clamps to 512×256; new CVars `nameplateMaxVerticalDistance(AtMaxRange)`.
- Classic-style mechanics: energy ticks + 5-second mana rule (show a tick bar), hunter pet
  happiness/loyalty + ammo, no totem bar, 40-player raids (8 groups), one spec per class + dual spec.
- Combat log is restricted: no interrupt announcer, no combat-log-based features.
- Creature GUIDs have obfuscated server/spawn IDs (NPC ID still parsable: verify in game).

## 3. Architecture

Separate addon folder **`RidersOfBrohan_UI`** (final name with the product rename), optional companion
of the quest guide. Every module can be turned off; ElvUI stays usable until we cover a module.

```
RidersOfBrohan_UI/
  RidersOfBrohan_UI.toc          ## Interface: 16001, SavedVariables: ROBUI_DB, PerCharacter: ROBUI_Char
  Libs/                      oUF (upstream, MIT), LibActionButton-1.0, LibSharedMedia-3.0, LibCustomGlow-1.0, LibDispel
  Core/
    Init.lua                 namespace, module registry (explicit order), xpcall per module, events (one shared frame)
    Forever.lua              all Forever quirks (names, bank, frames to hide, paging strings)
    Safe.lua                 secret-safe helpers: IsSecret, CanUse, curves, abbreviate config, restriction state
    Settings.lua             schema (defaults + types + ranges), two scopes (account, profile), versioned migrations
    Profiles.lua             per character/role profiles, dual-spec switch, import/export (CBOR→Deflate→Base64, defaults stripped)
    Scale.lua                pixel-perfect: perfect = 768/screenH, mult = perfect/scale, Snap(x)
    Style.lua                explicit helpers (no metatable injection): Backdrop, Border, Font, StatusBar, Button states
    Movers.lua               edit mode: movers, snap, grid, nudge, edge-relative anchors, presets as read-only data + deltas
    SecureQueue.lua          deferred secure ops until out of combat
    Presets.lua              layouts per role + class adjustments (section 6)
    AIBridge.lua             reads the AI's proposed `ui` section; preview + apply; writes current UI state to the snapshot
    Config/                  our clean settings window (own frame; also registered in Blizzard Settings)
  Modules/
    ActionBars.lua           bars 1-10, stance, pet, micro; paging; fade; keybind mode; override bindings
    UnitFrames/              player, target, ToT, focus, pet, party, raid (one header set, size-driven), boss
    Auras.lua                player buffs/debuffs via AuraContainer (+ weapon imbues)
    Nameplates.lua           oUF nameplates; quest-objective marks from OUR quest data (no tooltip scanning)
    Bags.lua                 one combined bag + bank grid; ilvl, quality, quest, junk, "sell/AH/keep" tags from our data
    Tooltip.lua              TooltipDataProcessor; quest progress/drop chance lines from our data
    Minimap.lua              square minimap, clean buttons, coords, hide Forever extras
    InfoBar.lua              datatexts: gold, durability, bags, fps/ms, time, XP, coords, location
    Chat.lua                 message filters + AddMessage wrapper only (no event-handler clone)
    Skins/                   toolkit + top 15 frames first
    Loot.lua                 clean loot + roll frames
```

**Load phases**: ADDON_LOADED → settings ready (readable early) → secure headers spawn early →
PLAYER_LOGIN: scale, media, modules in explicit order → first run: AI setup prompt.
Profile change: modules refresh in explicit order with dirty flags (no timed staggering).

## 4. Settings model (small on purpose)

- **Two scopes**: account (scale, media, shared filters) and profile (everything visible).
  Module on/off lives in the profile; turning a module on/off asks for one reload only when a
  secure module needs it.
- **Schema-driven**: each setting declares default, type, range, label, "basic"/"advanced", and
  which module to refresh. The same schema powers: the settings window, validation, the AI's
  `set_ui` tool, import/export and migrations.
- **Presets are read-only data; profiles store only deltas** from their preset. "Reset" means
  "drop the deltas".
- **Unit styles**: one shared style (font, texture, bar heights, text layout) + small per-unit
  overrides, instead of ElvUI's full copy per unit.
- Typical basic settings: UI scale; accent colour; font; per module: enable, size, position
  (movers), a few visibility toggles. Advanced: everything else.

## 5. AI control (full access)

- **Snapshot** (`/rob sync`) includes: screen resolution + UI scale, current UI profile (preset id +
  deltas), mover positions, enabled modules, keybinds, bars, class/role/spec, group context.
- **MCP tools**:
  - `get_ui()`: current settings, preset, schema summary.
  - `list_ui_presets()`: role/class presets with descriptions.
  - `ui_schema(module?)`: every setting with type, range, meaning.
  - `set_ui(preset?, changes{path: value}, movers?)`: validated against the schema; written to the
    plan file as a proposal. In game: `/rob setup` previews (what changes, shown with movers),
    one click applies (out of combat). Same safety pattern as `/rob bars`.
- **Playbook** (`ai/ui.md`): how to choose a preset from class + role + screen size; healer vs DPS
  priorities; keep the player's keybind logic (e.g. Naga side buttons = heals); never change
  what the player didn't ask about; explain each change in one line.
- **First run**: the addon shows "Set up with AI" (runs the companion with a setup task) or
  "Use recommended preset" (no AI needed).

## 6. Presets: role layouts + class adjustments (our own design)

### Role layouts (screen positions at 1080p-equivalent, scaled)

| Element | DPS melee | DPS ranged/caster | Tank | Healer |
|---|---|---|---|---|
| Player frame | left of centre, low | left of centre, low | left of centre, low | left, low |
| Target frame | right of centre, low | right of centre, low | right of centre, low | right, low |
| Player cast bar | under player | **centre, above bars** | under player | **centre** |
| Target cast bar | under target, big | under target | **big, centre-high** (interrupts) | under target |
| Party/raid | small, left side | small, left side | small, left side | **large, bottom-centre above bars** |
| Raid debuffs | off | off | own debuffs | **on, dispellable highlighted** |
| Heal prediction | off | off | on (incoming) | **on + absorbs** |
| HoT indicators | off | off | off | **on (class list)** |
| Nameplates | threat colour off | threat colour off | **threat colour + off-tank** | friendly names only |
| Action bars | 3 rows centre | 3 rows centre | 3 rows centre | 2 rows centre + side bar |
| Buffs/debuffs | top right | top right | top right + big defensive icons | top right |

### Class adjustments (Forever's 9 classes: verify list in game)

| Class | Roles offered | Extras |
|---|---|---|
| Warrior | Tank, DPS melee | stance bar; stance paging; rage; Sunder/Thunder Clap debuff watch on target |
| Paladin | Healer, Tank, DPS melee | aura bar (stance bar); seal/judgement watch; Blessing reminders |
| Hunter | DPS ranged | pet bar + pet frame with happiness; ammo count; aspect bar; tracking |
| Rogue | DPS melee | combo points; energy tick bar; stealth paging; poisons (weapon imbue icons) |
| Priest | Healer, DPS caster | Shadowform paging; 5-second-rule mana tick; Weakened Soul on group frames |
| Shaman | Healer, DPS caster, DPS melee | totem tracking (no totem bar); weapon imbues; 5s rule |
| Mage | DPS caster | 5s rule; Arcane Intellect reminder; Polymorph target mark |
| Warlock | DPS caster | pet bar + pet frame; soul shard count; DoT watch on target |
| Druid | Healer, Tank, DPS melee, DPS caster | form paging (bear/cat/stealth/moonkin); combo points in cat; HoT indicators |

Presets also set the **action bar logic** from our existing Bars module: damage on the number
row, heals/dispels on side-button keys (as on the owner's Naga), utility on letters.

## 7. Visual style

- Backdrop: near-black (0.08) at 90% for panels, solid for unit frames; 1px border (pure black,
  or accent on hover/focus); optional soft 2px shadow.
- Accent colour: class colour by default (one setting); used for hover borders, scroll thumbs,
  selected tabs, close-X hover.
- Fonts: one UI font (clean sans) + one numbers font; outlines only on small text over bars.
- Bars: flat texture; health class-coloured or dark with coloured text (preset choice);
  smooth native interpolation.
- Icons cropped edge-to-edge; quality = 1px coloured border.
- Whole-pixel spacing everywhere (Scale.Snap).

## 8. Quest UI (from the roadmap) shares this suite

Map + minimap pins (all quests; class/profession quests in their own colours), our tracker,
tooltip lines, nameplate quest marks from our data, all styled by `Core/Style.lua`.

## 9. Build order

1. Core: Init, Forever, Safe, Settings (schema), Scale, Style, Movers, SecureQueue, Profiles.
2. AI bridge + MCP tools (`get_ui`, `set_ui`, `ui_schema`, presets) + `/rob setup` preview/apply.
3. Action bars (LAB) with paging, fade, keybind mode.
4. Unit frames (oUF): player, target, ToT, pet, focus; then party/raid; secret-safe elements only.
5. Auras (AuraContainer) + cast bars.
6. Nameplates (with quest marks from our data).
7. Bags + tooltip + minimap + info bar.
8. Skins (top 15 frames), chat filters, loot.
9. Presets polish + playbook + tests (Lua stub + forced-restriction CVar test in game).

ElvUI and Questie stay installed until each replacement module is verified in game; the new UI
is not installed into the game folder until the owner says so.
