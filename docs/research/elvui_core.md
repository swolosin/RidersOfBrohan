# ElvUI study: core (design notes, no code copied)

Source: local ElvUI v16.01, Game/Shared/{General,Defaults,Layout,Media,Tags,Filters,Developer}, ElvUI_Options, ElvUI_Libraries.

## Architecture
- One AceAddon engine; ~25 modules created up front; each file registers its module; Initialize wrapped in xpcall.
- Phases: ADDON_LOADED builds temp db from defaults+SV (settings readable early) -> secure unit headers spawn early ->
  PLAYER_LOGIN: real DB, fonts, UI scale, media, colour/abbreviation curves, module init, movers -> install wizard if first run.
- Profile change: staggered per-module refresh (0.02s delays) - avoid; use explicit order/dirty flags.
- CallbackHandler events, coroutine batching (paused in combat), plugin registry.

## Settings
- Three scopes: profile (live), global (scale, aura filters, shared), private (per-char module enables; reload). Simplify to 2.
- Forever profile keys: "First Last" (UnitNameUnmodified); realm key = ruleset label (PvE/PvP/RP/RP-PvP/Hardcore).
- Dual spec via GetNumSpecGroups/GetActiveSpecGroup (Forever has dual spec, one spec per class).
- Import/export: CBOR (C_EncodingUtil.SerializeCBOR) -> Deflate -> Base64 with a prefix; strip default values first. KEEP.
- Options: AceConfig tree built with helper; get/set map path -> db key -> module update. Thousands of keys, per-unit copies.
  Players change: UI scale, font/texture, colours, unit frame sizes+positions, text tags, bar count/size/visibility,
  chat size, datatext slots, aura filters.

## Pixel perfect (KEEP the math)
- perfect = 768 / physical screen height; mult = perfect / UIScale = one physical pixel; Scale(x) snaps to mult.
- Auto scale clamp 0.4-1.15; apply UIParent scale out of combat; own parent frame for everything; recompute on UI_SCALE_CHANGED.
- Disable pixel snapping on textures/status bars (SetSnapToPixelGrid(false), SetTexelSnappingBias(0)).
- 12.0: skip backdrop setup when frame size is secret.

## Movers (KEEP behaviour)
- Hidden draggable button per frame; parent anchored to mover; follows size changes.
- Saved "POINT,Parent,RELPOINT,x,y" with anchor chosen by screen thirds/halves (edge-relative => resolution-safe).
- Snap to other movers, wheel/arrow nudge (+modifiers), reset/hide shortcuts, grid overlay, auto-hide in combat, type filters.

## Install wizard
- Steps: CVars, chat, profile, layout (Melee/tank, Healer, Ranged caster, + big "Anniversary"), theme, UI scale, auras, finish.
- Role layouts differ mostly by MOVER POSITIONS: casters get centre castbars; healer also gets raid frames bottom-centre.

## Tags + SECRET VALUES (critical for Forever)
- Tag strings compiled once; prefix/suffix per bracket; event-batched updates via one timer (0.2s default), skip hidden frames.
- Detection: issecretvalue, issecrettable, canaccessvalue, ShouldUnitIdentityBeSecret, CanCompareUnitTokens, frame:HasSecretValues().
- Never do Lua math/compare/concat logic on secrets; guard with a NotSecret check, else fallback.
- Secret-safe APIs: UnitHealthPercent(unit, true, CurveConstants.ScaleTo100), UnitPowerPercent(unit, nil, true, CurveConstants.ScaleTo100),
  UnitHealthMissing, UnitPowerMissing, C_StringUtil.TruncateWhenZero, C_StringUtil.WrapString(str, prefix, suffix),
  AbbreviateNumbers(v, CreateAbbreviateConfig(breakpoints)), BreakUpLargeNumbers, FontString:SetFormattedText(secret ok).
- Colour: C_CurveUtil.CreateCurve / CreateColorCurve (SetType Linear/Step, AddPoint); UnitHealthPercent(unit, true, colorCurve) returns a colour.
  Dispel/aura border colours = step curves by dispel type. CreateDuration() for timers.
  Cooldown text: C_StringUtil.CreateNumericRuleFormatter + cooldown:SetCountdownFormatter.
- On Forever the old maths-based health tags don't exist; defaults are percent + short value + missing + absorbs.
- Modern aura filtering: boolean candidates (isBossAura, canApplyAura, isFromPlayerOrPlayerPet, isStealable...), not spell IDs.
- Restriction state: GetAddOnRestrictionState(Enum.AddOnRestrictionType); CVars addon*RestrictionsForced (Combat, Encounter,
  ChallengeMode, PvPMatch, Map, Chat) - useful for testing restricted mode out of combat!

## Forever branches
- WOW_PROJECT_CAMELOT; Forever gets all Modern secret/curve code paths.
- INPUT_DEVICE_INTERFACE_TRANSITION (gamepad<->keyboard) -> reload prompt.
- Classic-like: hunter pet happiness/loyalty/diet, [bonusbar:1/2/3] stance paging (priest Shadowform [form:1] -> page 7), no totem bar,
  QuestFont replacement, one spec per class.
- Bags -3..14, bank tabs 6..14; microbar 13 per row.

## Taint / perf (KEEP)
- Own static popup template; SetCVar only when different; combat guards + defer to PLAYER_REGEN_ENABLED;
  hooksecurefunc only; UnregisterEvent instead of replacing; warn if taintLog on.
- One shared event frame; debounced updates; StatusBarInterpolation on Modern instead of OnUpdate smoothing.

## Avoid
Option sprawl, 3 scopes, global metatable injection, positional-arg APIs, inline flavour branching (target Forever only),
migration cruft (version schema from day 1), delay-staggered refresh, two tag families, layouts mixed into profile
(keep presets as read-only data + store deltas), forked libraries.
