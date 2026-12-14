-- Minimal fake WoW API so the addon can be loaded and exercised outside the game.
-- Only what RidersOfBrohan touches; anything else is a permissive stub.
-- Every global defined here must exist on the Forever client (tests/check_api.py checks it), so a
-- test can never pass on a stubbed function the real game no longer has.

local function Stub()
	local o = {}
	return setmetatable(o, { __index = function(_, k)
		if k == "GetPoint" then return function() return "CENTER", nil, "CENTER", 0, 170 end end
		if k == "IsShown" then return function(self) return rawget(self, "_shown") ~= false end end
		if k == "SetShown" then return function(self, v) rawset(self, "_shown", not not v) end end
		if k == "Hide" then return function(self) rawset(self, "_shown", false) end end
		if k == "Show" then return function(self) rawset(self, "_shown", true) end end
		if k == "SetText" then return function(self, t) rawset(self, "_text", t) end end
		if k == "SetScript" then return function(self, n, fn) rawset(self, "_script_" .. n, fn) end end
		if k == "RegisterEvent" then return function(self, e) WOW.registered[e] = true end end
		return function() return Stub() end
	end })
end

WOW = { registered = {}, timers = {}, printed = {}, time = 1000, level = 14, zoneMap = 1436, px = 0.50, py = 0.50, facing = 0,
	quests = {}, faction = "Alliance", race = "Human", zoneText = "Westfall", skills = {} }

function CreateFrame() return Stub() end
UIParent = Stub()
GameTooltip = Stub()
UIErrorsFrame = { AddMessage = function() end }
DEFAULT_CHAT_FRAME = { AddMessage = function(_, m) table.insert(WOW.printed, m) end }
SlashCmdList = {}
function strtrim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
function GetTime() return WOW.time end
function time() return WOW.time end
function date() return "2026-12-04 12:00:00" end
function GetZoneText() return WOW.zoneText end
function GetSubZoneText() return "" end
function GetRealmName() return "TestRealm" end
function UnitName() return "Tester" end
-- WOW.npcSex = 2 / 3 makes a quest-window NPC male / female; nil = no NPC unit
-- WOW.group = { raid = false, units = { party1 = { level = 30, class = "MAGE" } } } puts the player in a group
function UnitExists(unit)
	if type(unit) == "string" and (unit:match("^party%d") or unit:match("^raid%d")) then return WOW.group ~= nil and WOW.group.units[unit] ~= nil end
	return unit ~= "npc" or WOW.npcSex ~= nil
end
local function GroupUnit(unit) return WOW.group and WOW.group.units[unit] end
function GetNumGroupMembers()
	if not WOW.group then return 0 end
	local n = 0
	for _ in pairs(WOW.group.units) do n = n + 1 end
	return WOW.group.raid and n or n + 1
end
function IsInRaid() return WOW.group ~= nil and WOW.group.raid == true end
function UnitIsUnit(a, b) return a == b or (b == "player" and GroupUnit(a) ~= nil and GroupUnit(a).me == true) end
function UnitSex(unit) return unit == "npc" and WOW.npcSex or 1 end
function UnitLevel(unit) local g = unit and GroupUnit(unit) return g and g.level or WOW.level end
function UnitRace() return "Human", WOW.race end
function UnitClass(unit)
	local g = unit and GroupUnit(unit)
	if g then return g.class, g.class end
	return "Priest", "PRIEST"
end
function UnitGUID(unit) return WOW.guids and WOW.guids[unit] end
function UnitFactionGroup() return WOW.faction end
function UnitXP() return 100 end
function UnitXPMax() return 1000 end
function GetXPExhaustion() return 500 end
function GetMoney() return WOW.money or 12345 end
function GetPlayerFacing() return WOW.facing end
function IsShiftKeyDown() return false end
C_UI = { Reload = function() WOW.reloaded = true end }
function strsplit(sep, s)
	local out = {}
	for part in (s .. sep):gmatch("(.-)" .. sep:gsub("%p", "%%%0")) do out[#out + 1] = part end
	return unpack(out)
end
NUM_TOTAL_EQUIPPED_BAG_SLOTS = 5
LOOT_ITEM_SELF = "You receive loot: %s"
LOOT_ITEM_SELF_MULTIPLE = "You receive loot: %sx%d"
LOOT_ITEM_PUSHED_SELF = "You receive item: %s"
LOOT_ITEM_PUSHED_SELF_MULTIPLE = "You receive item: %sx%d"
LOOT_ITEM_CREATED_SELF = "You create: %s."
LOOT_ITEM_CREATED_SELF_MULTIPLE = "You create: %sx%d."
-- Skills: WOW.skills = { { "Herbalism", rank, max } } (English names; the IDs below map them).
-- Like the real client, the list shows each profession twice.
local SKILL_ID = { Alchemy = 171, Blacksmithing = 164, Cooking = 185, Enchanting = 333, Engineering = 202,
	["First Aid"] = 129, Fishing = 356, Herbalism = 182, Leatherworking = 165, Mining = 186, Skinning = 393, Tailoring = 197,
	Riding = 762 }
local function SkillLines()
	local lines = { { name = "Professions", isHeader = true } }
	for _, s in ipairs(WOW.skills) do
		local a = { skillID = SKILL_ID[s[1]], name = s[1], rank = s[2], maxRank = s[3], isHeader = false }
		lines[#lines + 1] = a
		lines[#lines + 1] = a
	end
	return lines
end
C_SkillInfo = {
	GetNumSkillLines = function() return #SkillLines() end,
	GetSkillLineInfo = function(i) return SkillLines()[i] end,
	GetSkillLineInfoByID = function(id)
		for _, a in ipairs(SkillLines()) do if a.skillID == id then return a end end
	end,
}
C_Reputation = {
	GetNumFactions = function() return 0 end,
	GetFactionDataByIndex = function() return nil end,
	GetWatchedFactionData = function() return WOW.watched end,
}
function GetBuildInfo() return "1.60.1", "71309", "Dec 1 2026", 16001 end
function debugstack() return "[stub stack]" end
-- milliseconds, like the client's high-resolution timer; WOW.profileMs overrides it for tests
function debugprofilestop() return WOW.profileMs or os.clock() * 1000 end

C_Timer = {
	After = function(_, fn) table.insert(WOW.timers, fn) end,
	NewTicker = function(_, fn) return { fn = fn } end,
}
function WOW.RunTimers()
	local t = WOW.timers
	WOW.timers = {}
	for _, fn in ipairs(t) do fn() end
end

-- Two fake zones on one continent, each 1000x1000 yards, side by side (Westfall south of Elwynn)
local maps = {
	[1429] = { mapID = 1429, name = "Elwynn Forest", mapType = 3, parentMapID = 1415, origin = { 0, 0 } },
	[1436] = { mapID = 1436, name = "Westfall", mapType = 3, parentMapID = 1415, origin = { -1000, 1000 } },
	[1433] = { mapID = 1433, name = "Redridge Mountains", mapType = 3, parentMapID = 1415, origin = { 0, -1000 } },
	[1415] = { mapID = 1415, name = "Eastern Kingdoms", mapType = 2, parentMapID = 946 },
}
local function Vec(x, y) return { x = x, y = y, GetXY = function(v) return v.x, v.y end } end
CreateVector2D = Vec
-- Values from the Forever client's LuaEnum dump (Ketho/BlizzardInterfaceResources, forever)
Enum = {
	UIMapType = { Continent = 2, Zone = 3 },
	SpellBookSpellBank = { Player = 0, Pet = 1 },
	TooltipDataType = { Item = 0, Unit = 2 },
	TtsVoiceType = { Standard = 0 },
}
C_Map = {
	GetBestMapForUnit = function() return WOW.zoneMap end,
	GetPlayerMapPosition = function() return Vec(WOW.px, WOW.py) end,
	GetMapInfo = function(id) return maps[id] end,
	-- top-left of a map = origin; map x grows east (world -Y), map y grows south (world -X)
	GetWorldPosFromMapPos = function(id, v)
		local m = maps[id]
		if not (m and m.origin) then return nil end
		return 0, Vec(m.origin[1] - v.y * 1000, m.origin[2] - v.x * 1000)
	end,
}
C_QuestLog = {
	GetNumQuestLogEntries = function() return #WOW.quests end,
	GetInfo = function(i) return WOW.quests[i] end,
	IsQuestFlaggedCompleted = function(id) return WOW.flagged and WOW.flagged[id] or false end,
	IsComplete = function(id) for _, q in ipairs(WOW.quests) do if q.questID == id then return q.done end end end,
	GetQuestObjectives = function() return { { text = "Defias Thug slain: 3/8", finished = false, numFulfilled = 3, numRequired = 8 } } end,
	SetSelectedQuest = function(id) WOW.selectedQuest = id end,
	GetMaxNumQuests = function() return 25 end,
	GetLogIndexForQuestID = function(id)
		for i, q in ipairs(WOW.quests) do if q.questID == id then return i end end
	end,
	SetAbandonQuest = function() WOW.abandonPending = WOW.selectedQuest end,
	AbandonQuest = function()
		for i, q in ipairs(WOW.quests) do
			if q.questID == WOW.abandonPending then table.remove(WOW.quests, i) break end
		end
	end,
}
C_Container = {
	GetContainerNumSlots = function() return 16 end,
	GetContainerNumFreeSlots = function() return 5 end,
	GetContainerItemInfo = function(bag, slot)
		local e = WOW.bag and WOW.bag[bag .. ":" .. slot]
		if e then return { itemID = e.id, stackCount = e.count or 1, hyperlink = "item:" .. e.id } end
	end,
	UseContainerItem = function(bag, slot)
		table.insert(WOW.sold, bag .. ":" .. slot)
		WOW.bag[bag .. ":" .. slot] = nil
	end,
}
C_AddOns = {
	GetAddOnMetadata = function() return "test" end,
	IsAddOnLoaded = function(name) return WOW.loaded and WOW.loaded[name] or false end,
	LoadAddOn = function() return false, "MISSING" end,
}

-- Items: id -> { name, quality, sellPrice }
WOW.items = WOW.items or {}
WOW.sold = {}
C_Item = C_Item or {}
C_Item.GetItemInfo = function(x)
	local id = tonumber(tostring(x):match("(%d+)"))
	local it = id and WOW.items[id]
	if not it then return nil end
	return it.name, "item:" .. id, it.quality, 10, 1, "Misc", "Junk", 20, "", 0, it.sellPrice
end

-- Spellbook / action bars (Forever keeps every rank in the book)
WOW.book = {}      -- { { id, name, rank } }
WOW.actions = {}   -- slot -> spellID
WOW.cursor = nil
WOW.combat = false
local function bookEntry(id) for _, e in ipairs(WOW.book) do if e.id == id then return e end end end
C_Spell = {
	GetSpellName = function(id) return (WOW.spells and WOW.spells[id]) or (bookEntry(id) or {}).name end,
	GetSpellSubtext = function(id) local e = bookEntry(id) return e and e.rank and ("Rank " .. e.rank) or nil end,
	PickupSpell = function(id) WOW.cursor = id end,
}
C_SpellBook = {
	GetNumSpellBookSkillLines = function() return 1 end,
	GetSpellBookSkillLineInfo = function() return { itemIndexOffset = 0, numSpellBookItems = #WOW.book } end,
	GetSpellBookItemInfo = function(i)
		local e = WOW.book[i]
		return e and { name = e.name, subName = e.rank and ("Rank " .. e.rank) or "", spellID = e.id, isPassive = false }
	end,
	IsSpellKnown = function(id) return (WOW.knownSpells and WOW.knownSpells[id]) or bookEntry(id) ~= nil end,
}
-- WOW.bagCount[itemID] = how many you carry
C_Item.GetItemCount = function(id) return WOW.bagCount and WOW.bagCount[id] or 0 end
function GetActionInfo(slot) local id = WOW.actions[slot] if id then return "spell", id end end
function PlaceAction(slot) WOW.actions[slot] = WOW.cursor end
function ClearCursor() WOW.cursor = nil end
-- keybinds + macros
WOW.bindings = {}  -- command -> key
WOW.macros = {}    -- index -> { name, icon, body }
function GetBindingKey(cmd) return WOW.bindings[cmd] end
function GetNumMacros() local n = 0 for i in pairs(WOW.macros) do if i <= 120 then n = n + 1 end end return n, 0 end
function GetMacroInfo(i) local m = WOW.macros[i] if m then return m.name, m.icon, m.body end end
function GetMacroIndexByName(name) for i, m in pairs(WOW.macros) do if m.name == name then return i end end return 0 end
function CreateMacro(name, icon, body) local i = #WOW.macros + 1 WOW.macros[i] = { name = name, icon = icon, body = body } return i end
function EditMacro(i, _, _, body) WOW.macros[i].body = body return i end
function PickupMacro(i) WOW.cursor = "macro:" .. i end
C_ActionBar = { GetActionText = function() return nil end }
function GetCursorInfo() return WOW.cursor and "spell" or nil end
function UnitIsDeadOrGhost() return WOW.dead or false end
function InCombatLockdown() return WOW.combat end
-- travel: WOW.mounted / WOW.runSpeed, WOW.bind (GetBindLocation), WOW.hearthCD = { start, duration }
function IsMounted() return WOW.mounted or false end
function GetUnitSpeed() local r = WOW.runSpeed or 7 return WOW.mounted and r or 0, r, 0, 4.7 end
function GetBindLocation() return WOW.bind end
C_Container.GetItemCooldown = function() local c = WOW.hearthCD or { 0, 0 } return c[1], c[2], 1 end

-- Quest dialogs / merchant
WOW.questDialog = {}
function GetQuestID() return WOW.questDialog.id end
function GetTitleText() return WOW.questDialog.title end
function GetQuestText() return WOW.questDialog.text end
function GetObjectiveText() return WOW.questDialog.obj end
function GetProgressText() return WOW.questDialog.progress end
function GetRewardText() return WOW.questDialog.reward end
function GetRewardXP() return WOW.questDialog.xp or 0 end
function AcceptQuest() WOW.questDialog.accepted = true end
function IsQuestCompletable() return true end
function CompleteQuest() WOW.questDialog.completed = true end
function GetQuestLogRewardXP(id) return (WOW.questXP or {})[id] or 0 end
function CanMerchantRepair() return false end

-- Class trainer window: WOW.trainer = { tradeskill = false, hideUnavailable = false, type = 0,
--   services = { { name, sub, kind = "available"|"unavailable"|"used"|"header", cost, level, skill } } }
local function Svc(i) return WOW.trainer and WOW.trainer.services[i] or {} end
function GetNumTrainerServices() return WOW.trainer and #WOW.trainer.services or 0 end
-- the order Blizzard's own trainer window reads on Forever (Blizzard_TrainerUI/Mainline)
function GetTrainerServiceInfo(i) local s = Svc(i) return s.name, s.kind, 136243, s.level or 0, s.sub, s.skill end
function GetTrainerServiceCost(i) return Svc(i).cost or 0, 0, 0 end
function GetTrainerServiceLevelReq(i) return Svc(i).level or 0 end
function GetTrainerServiceSkillLine(i) return Svc(i).skill end
function GetTrainerServiceTypeFilter(kind) return not (kind == "unavailable" and WOW.trainer and WOW.trainer.hideUnavailable) end
function IsTradeskillTrainer() return WOW.trainer and WOW.trainer.tradeskill or false end
C_Trainer = { GetTrainerType = function() return WOW.trainer and WOW.trainer.type end }
