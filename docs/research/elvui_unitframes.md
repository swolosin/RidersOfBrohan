# ElvUI study: unit frames, nameplates, auras (design notes, no code copied)

## Spawning
- Single units: SecureUnitButtonTemplate (+ PingableUnitFrameTemplate), RegisterUnitWatch, unit attribute; *target units poll (0.1-0.5s).
- Boss/arena individual frames. Groups: SecureGroupHeaderTemplate; child template SecureUnitButtonTemplate +
  SecureHandlerStateTemplate + SecureHandlerEnterLeaveTemplate + Pingable; initialConfigFunction sets size.
- Raid size switching via visibility state drivers: party [@raid6,exists][@party1,noexists] hide;show;
  raid 6-20 / 21-30 / 31-40 by [@raidN,exists] checks. Forever: 40-man raids, always 8 groups.
- Sorting: groupBy CLASS / ASSIGNEDROLE (TANK,HEALER,DAMAGER,NONE) / GROUP; batch attribute changes.
- Tank/assist headers groupFilter MAINTANK/MAINASSIST.
- Hide Blizzard frames: reparent hidden + unregister; hook compact raid setup; hide CompactRaidFrameManager.

## Elements
Health, Power, castbar, class power (combo points), totems, EnergyManaRegen (energy tick + 5-second rule: Forever),
portrait, raid icon, ready check, resurrect, summon, role, leader/assist, PvP, phase, combat, resting, heal prediction + absorbs,
power prediction, threat glow, fader+range, info panel, dispel highlight (LibDispel; Forever = vanilla spell ranks, needs
ShowAllSpellRanks CVar toggled for rank checks), aura watch corner indicators, aura bars.
Dead on Forever: RaidDebuffs centre icon, Cutaway.

## SECRET-SAFE PATTERNS (the core of a Forever UI)
- Bars: UnitHealth/UnitHealthMax straight into SetMinMaxValues/SetValue(cur, Enum.StatusBarInterpolation.ExponentialEaseOut).
- Colour by value: C_CurveUtil.CreateColorCurve + AddPoint; UnitHealthPercent(unit, true, curve) / UnitPowerPercent(unit, nil, true, curve) -> colour.
- Class colour of secret token: C_ClassColor.GetClassColor(token).
- Text: UnitHealthPercent(u, true, CurveConstants.ScaleTo100) with %d; UnitHealthMissing/UnitPowerMissing + C_StringUtil.TruncateWhenZero;
  absorbs TruncateWhenZero(UnitGetTotalAbsorbs(u)); C_StringUtil.WrapString for prefix/suffix; AbbreviateNumbers(v, config).
- Heal prediction: CreateUnitHealPredictionCalculator() + clamp modes; UnitGetDetailedHealPrediction(unit,'player',calc);
  calc:GetIncomingHeals()/GetDamageAbsorbs()/GetHealAbsorbs(); over-indicator tex:SetAlphaFromBoolean(clamped,1,0).
- Castbar: UnitCastingDuration/UnitChannelDuration -> bar:SetTimerDuration(d, interp, StatusBarTimerDirection.*);
  text from bar:GetTimerDuration():GetRemainingDuration(); non-interruptible shield pre-tinted + Shield:SetAlphaFromBoolean(notInterruptible, a, 0).
  Forever: UNIT_SPELLCAST_SUCCEEDED stops casts; player casts start on UNIT_SPELLCAST_SENT.
- Auras: C_UnitAuras.GetAuraDuration -> Cooldown:SetCooldownFromDurationObject; GetAuraApplicationDisplayCount; SetAlphaFromBoolean;
  duration:EvaluateRemainingPercent(colorCurve)/EvaluateRemainingDuration(stepCurve); C_UnitAuras.IsAuraFilteredOutByInstanceID(unit,id,'HARMFUL|RAID').
  Filter tokens: HELPFUL/HARMFUL + PLAYER, RAID, CANCELABLE, CROWD_CONTROL, BIG_DEFENSIVE, EXTERNAL_DEFENSIVE, RAID_IN_COMBAT,
  RAID_PLAYER_DISPELLABLE, DISPELLABLE, IMPORTANT, INCLUDE_NAME_PLATE_ONLY, ! negation.
- Dispel colour: C_UnitAuras.GetAuraDispelTypeColor(unit, id, stepColorCurve) (None0 Magic1 Curse2 Disease3 Poison4 Enrage9 Bleed11);
  second curve -> transparent for types I can't dispel.
- Range: UnitInRange secret -> frame:SetAlphaFromBoolean(inRange, inAlpha, outAlpha); C_Spell.IsSpellInRange for enemies.
- Threat: UnitThreatSituation usable as number.
- Restriction state: C_RestrictedActions.GetAddOnRestrictionState(Enum.AddOnRestrictionType.Combat|Encounter|ChallengeMode|PvPMatch|Map|Chat)
  (pcall); test with CVars addonCombatRestrictionsForced etc. Don't reconfigure aura containers while restricted.

## AuraContainer (Blizzard widget, Modern/Forever)
CreateFrame('AuraContainer', name, parent, 'CustomAuraContainerTemplate, DisableUntrustedLayoutScriptsTemplate')
- SetUnit, SetEnabled, UpdateAllAuras; AddAuraGroup(key, filter, {initializeFrame, candidateFilters, maxFrameCount, sortMethod, sortDirection, layout});
  SetAuraGroup*; AddAuraSlot for indicators; AddItemEnchantment (weapon imbues); flow layout setters (anchor, growth, axis, padding, max line).
- Sort: AuraContainerSortMethod.Default/Expiration/Name/AuraInstanceIDOnly/UnitFrameDebuff/BigDefensive/ImportantOnly.
- Buttons made by container, passed to initializeFrame; bind visuals declaratively: SetIcon, SetDurationCooldown, SetDurationBar,
  SetApplicationCount, SetSpellName, AddDispelTypeTexture, SetCancelAuraButtons('RightButtonUp').
- Candidate filters: includeSpellIDs/excludeSpellIDs, includeDispelTypes, maxDuration, canApplyAura, isBossAura, isBossOrRoleAura,
  isFromPlayerOrPlayerPet, isPriorityAura, isRoleAura, isStealable, nameplateShowAll, nameplateShowPersonal.
- Configure at login; enable only while parent shown; never reconfigure in restricted state.

## Nameplates
- On NAME_PLATE_UNIT_ADDED build our frame in C_NamePlate.GetNamePlateForUnit(unit); hide Blizzard plate (alpha 0, unregister),
  keep WidgetContainer/SoftTargetFrame with SetIgnoreParentAlpha.
- Forever hit testing: nameplate:ClearAllHitTestPoints(); nameplate:SetAllHitTestPoints(ourFrame); click-through via
  C_NamePlateManager.SetNamePlateHitTestInsets(Enum.NamePlateType.Enemy|Friendly, huge insets); SetStackingBoundsFrame (FPS fix).
- Types: PLAYER, FRIENDLY_PLAYER, FRIENDLY_NPC, ENEMY_PLAYER, ENEMY_NPC; colours by UnitSelectionType; threat colours (tank inversion).
- Quest icons: tooltip scan (C_TooltipInfo line types 17 QuestTitle / 18 QuestPlayer / 8 QuestObjective) -> WE CAN DO BETTER with our
  quest DB: objective NPC IDs from data (GUID npc id may be obfuscated? Forever obfuscates spawn/server IDs, npc id likely still present - verify).
- CVars: nameplateShowAll, overlap, motion, show friends/enemies by combat, etc. nameplateMaxVerticalDistance (Forever) unused by ElvUI.

## Role differences
Healer: big raid frames centre, debuffs + dispellable highlight + aura watch HoTs + heal prediction. DPS/Tank: small raid frames side;
tank: threat inversion on plates. Player/target castbars centred for casters.

## Avoid
Geometry flag soup, Classic/Modern dual paths, 600 pre-allocated containers, 3 raid profiles + hacks, eventless pollers where events exist,
tooltip-scan quest icons, Lua branching on secret fields. oUF upstream is MIT (usable); ElvUI's oUF_Plugins may not be.
