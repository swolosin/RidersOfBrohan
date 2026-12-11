# ElvUI study: action bars, bags, tooltip, maps, chat, databars, datatexts, misc (design notes, no code copied)

## Action bars
- Bar = SecureHandlerStateTemplate header + 12 LibActionButton (BSD) buttons; Forever: bars 1-10, 13-15.
- Paging driver: [overridebar]..; [vehicleui][possessbar]..; [shapeshift]..; [bar:2..6] N; [bonusbar:5] 11; + class string + default.
  Forever class paging: PRIEST [form:1] 7 (Shadowform); WARRIOR [bonusbar:1] 7; [bonusbar:2] 8; [bonusbar:3] 9;
  DRUID [bonusbar:1,nostealth] 7; [bonusbar:1,stealth] 8; [bonusbar:2] 10; [bonusbar:3] 9; [bonusbar:4] 10; ROGUE [bonusbar:1] 7; WARLOCK none.
- Visibility state driver default [vehicleui][overridebar] hide; show. Mouseover fade; global fade parent visible in combat/casting/target/etc.
- Keybinds: never bind Blizzard buttons; on UPDATE_BINDINGS ClearOverrideBindings + SetOverrideBindingClick(bar, key, buttonName)
  for each GetBindingKey(target); skip in combat, retry after. Short hotkey text (SHIFT- -> S).
- Keybind mode: overlay on hovered button captures key/mouse/wheel; Esc clears; Save/Discard; per-char bindings; cancel in combat.
- Cooldowns (SECRET-SAFE): native Cooldown frame + SetCountdownFormatter/AbbrevThreshold/MinimumCountdownDuration;
  cooldown:SetCooldownFromDurationObject(C_ActionBar.GetActionCooldownDuration(slot)); desaturate via
  durationObj:EvaluateRemainingDuration(curve) -> SetDesaturation; counts via C_ActionBar.GetActionDisplayCount;
  range via C_ActionBar.EnableActionRangeCheck + ACTION_RANGE_CHECK_UPDATE.
- Stance bar: StanceButtonTemplate; hide spares with scale 0.00001/alpha 0 (taint-safe). Pet bar: reparent PetActionButton1-10 + state driver.
- Micro bar Forever: no PlayerSpells/Achievement/EJ/Housing; adds LegacyMicroButton + ProfessionMicroButton.
- Extra/zone buttons NOT on Forever.
- Hide Blizzard bars: SetParent(hidden)+UnregisterAllEvents (MainMenuBar/MainActionBar, MultiBar*, Stance, Pet, Possess, Override,
  MicroButtonAndBagsBar); ActionBarButtonEventsFrame keep ACTIONBAR_SLOT_CHANGED + ACTIONBAR_UPDATE_COOLDOWN
  + (Forever) PLAYER_ENTERING_WORLD (gamepad pet button errors otherwise). Don't load bars if gamepad UI active.
- Edit Mode not used (own movers).

## Bags
- Combined bag + bank grids; slots ContainerFrameItemButtonTemplate, pre-created, shown per GetContainerNumSlots.
- Forever bank: containers 6..14 (CharacterBankTab_1..9 = base + 8 bags); bag holders are slots of Enum.BagIndex.Characterbanktab
  (slot 1 = base bank); purchased = slot <= C_Bank.FetchNumPurchasedBankTabs; C_Item.DoesItemExist(ItemLocation);
  events BANK_TABS_CHANGED, BANKFRAME_OPENED/CLOSED; purchase via secure click on Blizzard purchase button.
- Disable Blizzard bags: clear scripts/events/points + post-hook ToggleBag/ToggleBackpack/ToggleAllBags/OpenAllBags/CloseAllBags.
- Overlays: quality border, quest item/starter (GetContainerItemQuestInfo), ilvl (C_Item.GetCurrentItemLevel), BoE text, junk,
  new item glow (C_NewItems), cooldown, search (C_Container.SetItemSearch + INVENTORY_SEARCH_UPDATE).
- Sorting: prefer Blizzard SortBags/SortBankBags (custom 1k-line executor unnecessary). Junk: C_MerchantFrame.SellAllJunkItems.

## Tooltip
- TooltipDataProcessor.AddTooltipPostCall(Spell/Macro/Item/Unit); AddLinePreCall(SELLPRICE) on Modern (secrets crash MoneyFrame_Update).
- Forever names: UnitName returns (first, last) -> "First Last"; skip realm/guild realm logic.
- Guard every tooltip line read with not-secret check; "Targeted by" impossible (secret comparisons); inspect ilvl via NotifyInspect.
- Health bar text via UnitHealthPercent. IDs with modifier.

## Maps
- Minimap square mask, GetMinimapShape override, kill Forever DielFrame + MinimapCompassTextureUnderlay, zoom wheel, icon placement.
- World map coords via ScrollContainer:GetNormalizedCursorPosition + C_Map.GetBestMapForUnit.
- NO map pins in ElvUI: build quest pins with MapCanvasDataProviderMixin + WorldMapFrame:AddDataProvider + pin templates.

## Chat
- ElvUI clones the chat event handler (fragile). Prefer ChatFrame_AddMessageEventFilter + AddMessage wrapper.
- URL links + copy box, class-coloured names (GetPlayerInfoByGUID), short channels, spam throttle, history (store formatted lines).
- Secret messages / |K text = protected; GUID/sender may be secret.

## DataBars / DataTexts
- XP (rested + quest XP overlay), rep, threat (combat, guarded), hunter pet XP on Forever.
- Datatext panels with slots; LDB wrap; useful set: gold (cross-char), durability, bags, fps/ms, time, coords, location, mail, ilvl, XP.

## Misc
- AFK screen, custom loot + loot roll, raid utility (secure markers), item level on character/inspect (Forever slot 18 ranged),
  interrupt announce DISABLED on Forever (combat log restricted), auto repair, auto-accept invites, most valuable quest reward icon.
- Objective tracker auto-collapse in boss/arena via secure state driver; tutorials auto-acknowledged.

## Avoid
Flavour soup (target Forever only, one compat file), chat handler clone, 18 states per button, scattered secret checks
(centralise), custom bag sort, mover+Edit Mode hacks, many deferral flags (one secure-op queue), settings sprawl, dead features.
