-- luacheck config for the in-game addons (https://luacheck.readthedocs.io).
-- WoW runs Lua 5.1 (with a few extra string/table helpers), so std is lua51.
--
-- read_globals lists every client global the addon reads, and nothing else. tests/check_api.py
-- checks each one against the real WoW Forever client (tests/data/forever_api.txt, refreshed by
-- tools/update_forever_api.py) and fails on a name the client doesn't have, a deprecated shim,
-- or a name no code uses. Other addons (Questie, Auctionator, TSM) are read through _G.Name
-- behind a nil check, so they don't need to be listed.
std = "lua51"
max_line_length = false
codes = true
exclude_files = { "tests/**", ".tools/**" }
ignore = {
	"212/self", -- unused self
	"212/_.*",  -- unused args starting with _
	"211/_.*",
	"213",      -- unused loop vars
	"542",      -- empty if branch
}

-- Globals we create: SavedVariables, the slash command, the compartment button, the data addon's hook.
globals = {
	"RidersOfBrohanDB", "RidersOfBrohanCharDB", "ROBDB", "RidersOfBrohan_RegisterDB",
	"SLASH_RIDERSOFBROHAN1", "SLASH_RIDERSOFBROHAN2", "SlashCmdList", "RidersOfBrohan_OnAddonCompartmentClick",
}

read_globals = {
	-- Lua helpers WoW adds to 5.1
	"strtrim", "strsplit", "date", "time", "debugstack", "debugprofilestop", "issecretvalue",

	-- C_ namespaces
	"C_ActionBar", "C_AddOns", "C_AssistedCombat", "C_AuctionHouse", "C_ClassTalents", "C_Container",
	"C_GossipInfo", "C_Item", "C_Map", "C_QuestLog", "C_Reputation", "C_SkillInfo", "C_Spell",
	"C_SpellBook", "C_SuperTrack", "C_TTSSettings", "C_Texture", "C_Timer", "C_TradeSkillUI", "C_Traits", "C_UI",
	"C_VoiceChat",

	-- Plain API functions
	"BreakUpLargeNumbers", "CreateFrame", "CreateFromMixins", "GetBuildInfo", "GetTime", "InCombatLockdown",
	"IsShiftKeyDown", "GetCursorInfo", "ClearCursor",
	-- player and world
	"UnitClass", "UnitExists", "UnitIsUnit", "GetNumGroupMembers", "IsInRaid", "UnitSex", "UnitFactionGroup", "UnitGUID", "UnitIsDeadOrGhost", "UnitIsPlayer", "UnitLevel", "UnitName",
	"UnitRace", "UnitXP", "UnitXPMax", "GetXPExhaustion", "GetMoney", "GetRealmName", "GetBindLocation", "GetTaxiMapID", "UnitOnTaxi", "IsMounted", "GetUnitSpeed", "C_TaxiMap", "C_Bank",
	"GetZoneText", "GetSubZoneText", "GetPlayerFacing", "GetInventoryItemLink", "GetInventoryItemDurability",
	-- quest dialogs (the windows the player opens)
	"AcceptQuest", "CompleteQuest", "IsQuestCompletable", "GetQuestID", "GetLocale", "GetTitleText", "GetQuestText",
	"GetObjectiveText", "GetProgressText", "GetRewardText", "GetRewardXP", "GetQuestReward", "GetQuestItemLink",
	"GetNumQuestChoices", "GetNumActiveQuests", "GetActiveTitle", "SelectActiveQuest", "GetNumAvailableQuests",
	"GetAvailableQuestInfo", "SelectAvailableQuest", "GetQuestLogRewardXP",
	-- merchant
	"CanMerchantRepair", "GetRepairAllCost", "RepairAllItems",
	-- class trainer window (read only: Trainer.lua never buys)
	"GetNumTrainerServices", "GetTrainerServiceInfo", "GetTrainerServiceCost", "GetTrainerServiceLevelReq",
	"GetTrainerServiceSkillLine", "GetTrainerServiceTypeFilter", "IsTradeskillTrainer", "C_Trainer", "C_CurrencyInfo",
	-- action bars, macros, key bindings (out of combat only)
	"GetActionInfo", "PlaceAction", "GetBindingKey", "GetNumMacros", "GetMacroInfo", "GetMacroIndexByName",
	"CreateMacro", "EditMacro", "PickupMacro",

	-- Named frames
	"UIParent", "GameTooltip", "ItemRefTooltip", "UIErrorsFrame", "WorldMapFrame", "ObjectiveTrackerFrame",

	-- Blizzard's own Lua (FrameXML); tests/check_api.py names the file each comes from
	"DEFAULT_CHAT_FRAME", "ChatTypeInfo", "RAID_CLASS_COLORS", "RaidWarningUtil", "CreateVector2D", "UiMapPoint",
	"ItemLocation", "TooltipDataProcessor", "MapCanvasDataProviderMixin", "GetQuestDifficultyColor",
	"NUM_TOTAL_EQUIPPED_BAG_SLOTS", "Enum",
}
