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

-- Our globals
globals = {
	"ClaudeGuide", "ClaudeGuideDB", "ClaudeGuideCharDB",
	"SLASH_CLAUDEGUIDE1", "SLASH_CLAUDEGUIDE2", "SlashCmdList", "TomTom", "ClaudeGuide_OnAddonCompartmentClick",
}

-- WoW API used by the addon (read-only)
read_globals = {
	"C_AssistedCombat", "GetBindingKey", "GetMacroInfo", "GetNumMacros", "GetActionText", "GetMacroIndexByName", "EditMacro", "CreateMacro", "PickupMacro",
	"C_AddOns", "C_Map", "C_SuperTrack", "C_QuestLog", "C_Container", "C_Item", "C_Spell", "C_Timer",
	"SetAbandonQuest", "AbandonQuest",
	"C_SpellBook", "C_ClassTalents", "C_Traits", "C_GossipInfo", "InCombatLockdown", "GetCursorInfo", "GetActionInfo", "PlaceAction",
	"ClearCursor", "PickupSpell", "GetQuestID", "GetRewardXP", "GetTitleText", "AcceptQuest", "IsQuestCompletable", "CompleteQuest",
	"GetNumQuestChoices", "GetQuestReward", "GetQuestItemLink", "GetNumActiveQuests", "GetActiveTitle", "SelectActiveQuest",
	"GetNumAvailableQuests", "GetAvailableQuestInfo", "SelectAvailableQuest", "CanMerchantRepair", "GetRepairAllCost",
	"RepairAllItems", "GetQuestLogRewardXP", "BreakUpLargeNumbers", "GetQuestLogIndexByID", "SelectQuestLogEntry",
	"CreateFrame", "CreateVector2D", "UiMapPoint", "Enum", "UIParent", "GameTooltip", "UIErrorsFrame",
	"DEFAULT_CHAT_FRAME", "RaidNotice_AddMessage", "RaidWarningFrame", "ChatTypeInfo",
	"GetAddOnMetadata", "GetTime", "time", "date", "strtrim", "ReloadUI", "IsShiftKeyDown",
	"GetZoneText", "GetSubZoneText", "GetRealmName", "GetMoney", "GetXPExhaustion", "GetPlayerFacing",
	"UnitName", "UnitLevel", "UnitRace", "UnitClass", "UnitFactionGroup", "UnitXP", "UnitXPMax",
	"GetNumQuestLogEntries", "GetQuestLogTitle", "GetNumQuestLeaderBoards", "GetQuestLogLeaderBoard",
	"GetNumSkillLines", "GetSkillLineInfo", "GetProfessions", "GetProfessionInfo",
	"GetContainerNumSlots", "GetContainerNumFreeSlots", "GetContainerItemInfo",
	"GetItemInfo", "GetSpellInfo", "GetBuildInfo", "debugstack", "unpack", "GetNumTalentTabs", "GetNumTalents", "GetTalentInfo", "GetNumSpellTabs", "GetSpellTabInfo", "GetSpellBookItemName", "QuestieLoader", "Questie", "Auctionator", "TSM_API", "C_SpellBook",
}
