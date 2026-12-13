-- RidersOfBrohan: reads player state (quests, professions, xp, bags) and keeps a
-- snapshot in RidersOfBrohanCharDB.snapshot so the AI tools can read it from
-- WTF\...\SavedVariables\RidersOfBrohan.lua after a /reload or logout.
local _, ns = ...

local State = {}
ns.State = State

-- Quest log ------------------------------------------------------------------
-- Forever is the modern engine: C_QuestLog only (GetQuestLogTitle no longer exists).
-- Inside State.Pass (one Guide:Recompute) the list is read once and shared: Guide, the plan status
-- and the detours each asked for it, a fresh table per quest and objective every time. Callers only
-- read it. Outside a pass every call reads the log again.
local passQuests, passDepth = nil, 0
function State.Quests()
	if passQuests then return passQuests end
	local out = {}
	for i = 1, C_QuestLog.GetNumQuestLogEntries() do
		local info = C_QuestLog.GetInfo(i)
		if info and not info.isHeader and not info.isHidden and info.questID and info.questID > 0 then
			local q = { id = info.questID, title = info.title, level = info.level, objectives = {} }
			q.complete = C_QuestLog.IsComplete(info.questID) or false
			q.xp = GetQuestLogRewardXP(info.questID)
			for _, o in ipairs(C_QuestLog.GetQuestObjectives(info.questID) or {}) do
				q.objectives[#q.objectives + 1] = { text = o.text, done = o.finished, have = o.numFulfilled, need = o.numRequired }
			end
			out[#out + 1] = q
		end
	end
	if passDepth > 0 then passQuests = out end
	return out
end

-- fn(arg) with State.Quests() read at most once; nests. Returns fn's first two results. The pass
-- always ends, also when fn fails (the error, with its stack, goes on to the caller).
function State.Pass(fn, arg)
	passDepth = passDepth + 1
	local ok, a, b = xpcall(function() return fn(arg) end, ns.Traceback)
	passDepth = passDepth - 1
	if passDepth == 0 then passQuests = nil end
	if not ok then error(a, 0) end
	return a, b
end

-- Professions ------------------------------------------------------------------
-- Keyed by the English profession name (our data's key) whatever the client language,
-- through the skill line ID. Each entry: { rank, max, id, name = the client's own name }.
State.SKILL_IDS = {
	[171] = "Alchemy", [164] = "Blacksmithing", [185] = "Cooking", [333] = "Enchanting",
	[202] = "Engineering", [129] = "First Aid", [356] = "Fishing", [182] = "Herbalism",
	[165] = "Leatherworking", [186] = "Mining", [393] = "Skinning", [197] = "Tailoring",
}

local function AddSkill(out, a)
	if type(a) ~= "table" or a.isHeader or not a.skillID then return end
	local key = State.SKILL_IDS[a.skillID]
	if key and (a.rank or 0) > 0 and not out[key] then -- the skill list shows each profession twice
		out[key] = { rank = a.rank, max = a.maxRank, id = a.skillID, name = a.name }
	end
end

function State.Professions()
	local out = {}
	-- C_SkillInfo is the Forever skill API (the old GetSkillLineInfo is gone).
	for i = 1, C_SkillInfo.GetNumSkillLines() do AddSkill(out, C_SkillInfo.GetSkillLineInfo(i)) end
	-- a collapsed header hides its lines from the list; ask for each profession by ID too
	for id, key in pairs(State.SKILL_IDS) do
		if not out[key] then AddSkill(out, C_SkillInfo.GetSkillLineInfoByID(id)) end
	end
	return out
end

function State.Skill(name)
	local p = State.Professions()[name]
	return p and p.rank, p and p.max
end

-- Bags -------------------------------------------------------------------------
-- Carried bags are 0 (backpack) to NUM_TOTAL_EQUIPPED_BAG_SLOTS (5 = the reagent bag).
local function LastBag() return NUM_TOTAL_EQUIPPED_BAG_SLOTS or 5 end

function State.BagSpace()
	local free, total = 0, 0
	for bag = 0, LastBag() do
		total = total + (C_Container.GetContainerNumSlots(bag) or 0)
		free = free + (C_Container.GetContainerNumFreeSlots(bag) or 0)
	end
	return free, total
end

-- Item in bag slot -> itemID, count, link, isBound, isLocked
function State.BagItem(bag, slot)
	local info = C_Container.GetContainerItemInfo(bag, slot)
	if info then return info.itemID, info.stackCount, info.hyperlink, info.isBound, info.isLocked end
end

function State.EachBagItem(fn)
	for bag = 0, LastBag() do
		for slot = 1, (C_Container.GetContainerNumSlots(bag) or 0) do
			local itemID, count, link, bound, locked = State.BagItem(bag, slot)
			if itemID then fn(bag, slot, itemID, count or 1, link, bound, locked) end
		end
	end
end

-- Talents & spellbook (for Claude's class coaching) ------------------------------
local function TraitTalents()
	local out = {}
	local CT, TR = C_ClassTalents, C_Traits
	local cfg = CT and CT.GetActiveConfigID and CT.GetActiveConfigID()
	if not (cfg and TR and TR.GetConfigInfo) then return out end
	local ci = TR.GetConfigInfo(cfg)
	for _, treeID in ipairs(ci and ci.treeIDs or {}) do
		for _, nodeID in ipairs(TR.GetTreeNodes(treeID) or {}) do
			local n = TR.GetNodeInfo(cfg, nodeID)
			if n and (n.currentRank or 0) > 0 then
				local e = n.activeEntry and TR.GetEntryInfo(cfg, n.activeEntry.entryID)
				local d = e and e.definitionID and TR.GetDefinitionInfo(e.definitionID)
				local sid = d and (d.spellID or d.overriddenSpellID)
				local name = (sid and C_Spell and C_Spell.GetSpellName(sid)) or (d and d.overrideName) or ("node " .. nodeID)
				out[#out + 1] = { name = name, rank = n.currentRank, max = n.maxRanks }
			end
		end
	end
	return out
end

-- Forever talents are trait trees (C_ClassTalents / C_Traits); the old GetTalentInfo is gone.
function State.Talents()
	local ok, t = pcall(TraitTalents)
	return ok and t or {}
end

-- Which talent namespaces this client has, with their functions (UNCONFIRMED how Forever's
-- Classic talent trees map onto C_Traits; Claude reads this from the snapshot).
function State.TalentApi()
	local found = {}
	for _, ns_ in ipairs({ "C_ClassTalents", "C_Traits", "C_SpecializationInfo", "C_Talent", "C_TalentTree" }) do
		local t = _G[ns_]
		if type(t) == "table" then
			local fns = {}
			for k, v in pairs(t) do if type(v) == "function" then fns[#fns + 1] = k end end
			table.sort(fns)
			found[#found + 1] = ns_ .. ": " .. table.concat(fns, ",")
		end
	end
	return found
end

function State.Spells()
	local out = {}
	-- Forever (modern engine): C_SpellBook skill lines, the modern spellbook API
	local SB = C_SpellBook
	local bank = Enum.SpellBookSpellBank.Player
	for line = 1, (SB.GetNumSpellBookSkillLines() or 0) do
		local info = SB.GetSpellBookSkillLineInfo(line)
		if type(info) == "table" and not info.shouldHide then
			local offset = info.itemIndexOffset or 0
			for i = offset + 1, offset + (info.numSpellBookItems or 0) do
				local ok, item = pcall(SB.GetSpellBookItemInfo, i, bank)
				if ok and type(item) == "table" and item.name and not item.isPassive then
					local sub = item.subName
					out[#out + 1] = (sub and sub ~= "") and (item.name .. " (" .. sub .. ")") or item.name
				end
			end
		end
	end
	return out
end

-- Forever reports INVTYPE_NON_EQUIP_IGNORE (not "") for items you can't wear.
function State.EquipSlot(equipLoc)
	if type(equipLoc) ~= "string" or equipLoc == "" or equipLoc == "INVTYPE_NON_EQUIP_IGNORE" then return nil end
	return equipLoc
end

-- Bag contents with values (for Claude's bag / profession / AH planning) ------------
function State.Bags()
	local byID = {}
	local GetInfo = C_Item.GetItemInfo
	local ah = _G.Auctionator and _G.Auctionator.API and _G.Auctionator.API.v1
	State.EachBagItem(function(bag, _, itemID, count, link, bound)
		local e = byID[itemID]
		if not e then
			local name, _, quality, ilvl, reqLevel, class, subclass, _, equipLoc, _, sellPrice = GetInfo(link or itemID)
			e = { id = itemID, name = name or (link and link:match("%[(.-)%]")), count = 0, quality = quality,
				ilvl = ilvl, req = reqLevel, type = class, subtype = subclass, slot = State.EquipSlot(equipLoc),
				vendor = sellPrice, bound = bound or nil, bags = {} }
			if ah and ah.GetAuctionPriceByItemID then
				local ok, p = pcall(ah.GetAuctionPriceByItemID, "RidersOfBrohan", itemID)
				if ok then e.ah = p end
			end
			byID[itemID] = e
		end
		e.count = e.count + count
		e.bags[bag] = true
	end)
	local out = {}
	for _, e in pairs(byID) do
		local b = {}
		for bag in pairs(e.bags) do b[#b + 1] = bag end
		e.bags = b
		out[#out + 1] = e
	end
	table.sort(out, function(a, b) return (a.name or "") < (b.name or "") end)
	return out
end

-- Snapshot for the AI tools ------------------------------------------------------
-- Blizzard's Single-Button Assistant (one-button rotation), if this client has it
function State.Assisted()
	local A = C_AssistedCombat
	if not A then return { exists = false } end
	local out = { exists = true }
	if A.IsAvailable then
		local ok, avail, reason = pcall(A.IsAvailable)
		out.available, out.reason = ok and avail or false, ok and reason or nil
	end
	if A.GetActionSpell then
		local ok, id = pcall(A.GetActionSpell)
		out.spell = ok and id or nil
	end
	return out
end

-- Profile: what the character has done and carries, for the AI and the quest availability engine.
function State.CompletedQuests()
	local Q = C_QuestLog
	if not (Q and Q.GetAllCompletedQuestIDs) then return nil end
	local ok, ids = pcall(Q.GetAllCompletedQuestIDs)
	if not ok or type(ids) ~= "table" then return nil end
	table.sort(ids)
	return ids
end

local GEAR_SLOTS = { 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 }
function State.Gear()
	local out = {}
	for _, slot in ipairs(GEAR_SLOTS) do
		local link = GetInventoryItemLink("player", slot)
		if link then
			local id = tonumber(link:match("item:(%d+)"))
			local name = link:match("%[(.-)%]")
			local ilvl = C_Item.GetDetailedItemLevelInfo(link)
			local _, _, quality = C_Item.GetItemInfo(link)
			out[#out + 1] = { slot = slot, id = id, name = name, ilvl = ilvl, quality = quality,
				durability = (function() local c, m = GetInventoryItemDurability(slot) return c and m and m > 0 and math.floor(c / m * 100) or nil end)() }
		end
	end
	return out
end

function State.Reputation()
	local out = {}
	for i = 1, C_Reputation.GetNumFactions() do
		local f = C_Reputation.GetFactionDataByIndex(i)
		if f and not f.isHeader and f.name then
			out[#out + 1] = { id = f.factionID, name = f.name, standing = f.reaction, value = f.currentStanding,
				min = f.currentReactionThreshold, max = f.nextReactionThreshold }
		end
	end
	return out
end

-- The quest data lists races by English name ("Human", "Night Elf", "High Order Skyborne").
-- UnitRace's first value is the client's own name; its second is a fixed token, so map that.
local RACE_BY_TOKEN = {
	Human = "Human", Orc = "Orc", Dwarf = "Dwarf", NightElf = "Night Elf", Scourge = "Undead",
	Tauren = "Tauren", Gnome = "Gnome", Troll = "Troll",
}
function State.RaceName()
	local localName, token = UnitRace("player")
	-- Forever's Skyborne tokens are UNCONFIRMED, so they fall back to the client's name
	return RACE_BY_TOKEN[token] or localName
end

-- UnitSex: 2 male, 3 female (1 unknown)
function State.Gender()
	local n = UnitSex and UnitSex("player")
	return n == 2 and "male" or n == 3 and "female" or nil
end

-- Played time: only recorded when the player types /played themselves (we never ask the server, so
-- nothing extra appears in their chat).
ns:On("TIME_PLAYED_MSG", function(_, total, level)
	if ns.char and type(total) == "number" then
		ns.char.played = { total = total, level = type(level) == "number" and level or nil, at = time() }
	end
end)

-- Bank: readable only while the bank window is open, so we keep what it held the last time.
-- The retail 11.2+ bank (which Forever's engine has) is tabs: C_Bank.FetchPurchasedBankTabIDs gives
-- their container IDs. Enum.BankType.Character = 0 there (UNCONFIRMED: not in the Forever enum dump).
-- Older banks: the main bank (-1) and the bank bags after the carried ones.
local BANK_CHARACTER = 0
function State.BankContainers()
	local ids = {}
	if C_Bank and C_Bank.FetchPurchasedBankTabIDs then
		local ok, tabs = pcall(C_Bank.FetchPurchasedBankTabIDs, BANK_CHARACTER)
		if ok and type(tabs) == "table" then
			for _, id in ipairs(tabs) do ids[#ids + 1] = id end
		end
	end
	if #ids == 0 then
		ids[1] = -1
		for bag = LastBag() + 1, LastBag() + 7 do ids[#ids + 1] = bag end
	end
	return ids
end

-- Pure (tested): { [containerID] = { { id, count, name } } } -> sorted { { id, name, count } }, free, total
function State.SummariseBank(contents, slots)
	local byID, free, total = {}, 0, 0
	for cid, items in pairs(contents) do
		total = total + (slots[cid] or 0)
		free = free + (slots[cid] or 0) - #items
		for _, it in ipairs(items) do
			local e = byID[it.id]
			if not e then e = { id = it.id, name = it.name, count = 0 } byID[it.id] = e end
			e.count = e.count + (it.count or 1)
		end
	end
	local out = {}
	for _, e in pairs(byID) do out[#out + 1] = e end
	table.sort(out, function(a, b) return a.id < b.id end)
	return out, free, total
end

local bankOpen = false
function State.ScanBank()
	if not (bankOpen and ns.char) then return end
	local contents, slots = {}, {}
	for _, cid in ipairs(State.BankContainers()) do
		local n = C_Container.GetContainerNumSlots(cid) or 0
		if n > 0 then
			slots[cid], contents[cid] = n, {}
			for slot = 1, n do
				local info = C_Container.GetContainerItemInfo(cid, slot)
				if info and info.itemID then
					local list = contents[cid]
					list[#list + 1] = { id = info.itemID, count = info.stackCount, name = info.hyperlink and info.hyperlink:match("%[(.-)%]") }
				end
			end
		end
	end
	if next(slots) == nil then return end -- nothing readable: keep the last good copy
	local items, free, total = State.SummariseBank(contents, slots)
	ns.char.bank = { at = time(), items = items, free = free, total = total }
end
ns:On("BANKFRAME_OPENED", function()
	bankOpen = true
	C_Timer.After(0.5, ns.Guard("bank", State.ScanBank))
end)
ns:On("BANKFRAME_CLOSED", function() bankOpen = false end)
ns:On("PLAYERBANKSLOTS_CHANGED", function() if bankOpen then ns.Safe("bank", State.ScanBank) end end)
ns:On("BAG_UPDATE_DELAYED", function() if bankOpen then ns.Safe("bank", State.ScanBank) end end)

-- Party / raid ---------------------------------------------------------------------
-- { size, raid, members = { { level, class }, ... } } for the AI and the party coach. size counts
-- the player (1 when solo); members are the others. No names: the snapshot keeps only level and
-- class token, so nothing about other players ends up in the saved file.
function State.Party()
	local n = GetNumGroupMembers() or 0
	local raid = n > 0 and IsInRaid() or false
	local out = { size = math.max(n, 1), raid = raid, members = {} }
	if n <= 1 then return out end
	-- party units are party1..party4 (the player isn't one); raid units raid1..raid40 include the player
	local prefix, last = "party", math.min(n - 1, 4)
	if raid then prefix, last = "raid", math.min(n, 40) end
	for i = 1, last do
		local unit = prefix .. i
		if UnitExists(unit) and not UnitIsUnit(unit, "player") then
			local _, class = UnitClass(unit)
			local level = UnitLevel(unit)
			out.members[#out.members + 1] = { level = level and level > 0 and level or nil, class = class }
		end
	end
	return out
end

function State.Profile()
	return {
		raceName = State.RaceName(), -- English name, matches the quest data's race lists
		gender = State.Gender(),
		played = ns.char and ns.char.played or nil, -- seconds, as of the player's last /played
		bank = ns.char and ns.char.bank or nil, -- as of the last time the bank window was open
		hearth = GetBindLocation and GetBindLocation() or nil,
		completed = State.CompletedQuests(),
		gear = State.Gear(),
		reputation = State.Reputation(),
		logistics = ns.Logistics and ns.Logistics.Profile() or nil,
		-- class training: the trainer's list as last seen, what's due now and next, riding goal (Trainer.lua)
		training = ns.Trainer and (function() local ok, t = pcall(ns.Trainer.Profile) return ok and t or nil end)() or nil,
		-- recipe IDs each profession window listed as learned (UNCONFIRMED: equal to our data's spell IDs)
		recipes = ns.QuestData and ns.QuestData.RecipesProfile() or nil,
	}
end

function State.Snapshot()
	if not ns.char then return end
	local mapID, x, y = ns.Map.PlayerPos()
	local free, total = State.BagSpace()
	local _, race = UnitRace("player")
	local _, class = UnitClass("player")
	local s = {
		time = time(), date = date("%Y-%m-%d %H:%M:%S"),
		name = UnitName("player"), realm = GetRealmName(), race = race, class = class,
		faction = UnitFactionGroup("player"), level = UnitLevel("player"),
		xp = UnitXP("player"), xpMax = UnitXPMax("player"), rested = GetXPExhaustion() or 0,
		money = GetMoney(), zone = ns.Map.CurrentZone(), zoneLocal = GetZoneText(), subzone = GetSubZoneText(),
		mapID = mapID, x = x and math.floor(x * 1000) / 10, y = y and math.floor(y * 1000) / 10,
		bagsFree = free, bagsTotal = total,
		quests = State.Quests(), professions = State.Professions(),
		planStatus = ns.Guide and ns.Guide.PlanStatus and ns.Guide:PlanStatus() or nil, questing = ns.char.questing ~= false,
		bars = ns.Bars and ns.Bars.Snapshot() or nil, assisted = State.Assisted(),
		talents = State.Talents(), talentApi = State.TalentApi(), spells = State.Spells(), bags = State.Bags(),
		mode = ns.char.mode, gather = ns.char.gather,
		goal = ns.Guide and ns.Guide.current and {
			kind = ns.Guide.current.kind, title = ns.Guide.current.title, zone = ns.Map.Name(ns.Guide.current.mapID),
			x = ns.Guide.current.x and math.floor(ns.Guide.current.x * 1000) / 10,
			y = ns.Guide.current.y and math.floor(ns.Guide.current.y * 1000) / 10,
		} or nil,
		questie = ns.Questie and ns.Questie.Ready() or false,
		party = (function() local ok, p = pcall(State.Party) return ok and p or nil end)(),
		profile = (function() local ok, p = pcall(State.Profile) return ok and p or { error = tostring(p) } end)(),
		addon = ns.version,
	}
	ns.char.snapshot = s
	return s
end

-- Event log the AI tools read ------------------------------------------------------
ns:On("PLAYER_LEVEL_UP", function(_, level) ns.Log("level", "Reached level " .. tostring(level)) end)
ns:On("QUEST_ACCEPTED", function(_, a, b)
	local id = b or a
	local title = C_QuestLog and C_QuestLog.GetTitleForQuestID and C_QuestLog.GetTitleForQuestID(id)
	ns.Log("quest_accept", (title or "quest") .. " (" .. tostring(id) .. ")")
end)
ns:On("QUEST_TURNED_IN", function(_, id, xp, money)
	ns.Log("quest_done", ("quest %s turned in: %s xp, %s"):format(tostring(id), tostring(xp or 0), ns.Money(money or 0)))
end)
ns:On("ZONE_CHANGED_NEW_AREA", function() ns.Log("zone", "Entered " .. (GetZoneText() or "?")) end)
ns:On("PLAYER_DEAD", function() ns.Log("death", "Died in " .. (GetZoneText() or "?")) end)
-- At logout the client has already emptied money/bags (2026-12-05: a logout overwrote a good
-- snapshot with money=0 and no bags). So never snapshot at logout; instead keep it fresh while
-- playing: shortly after login, every 2 minutes, and when money or bags change.
-- Looting fires BAG_UPDATE_DELAYED every few seconds while you fight, and a snapshot reads the whole
-- character (spells, talents, bags, bars), so bag and money changes wait SNAP_WAIT seconds and never
-- run in combat: they run when combat ends instead.
State.SNAP_WAIT = 15
local pendingSnap, snapAfterCombat = false, false
local function SnapSoon()
	if pendingSnap then return end
	if InCombatLockdown() then snapAfterCombat = true return end
	pendingSnap = true
	C_Timer.After(State.SNAP_WAIT, function()
		pendingSnap = false
		if InCombatLockdown() then snapAfterCombat = true return end
		ns.Safe("snapshot", State.Snapshot)
	end)
end
ns:On("PLAYER_REGEN_ENABLED", function()
	if snapAfterCombat then snapAfterCombat = false SnapSoon() end
end)
ns:On("CG_READY", function()
	C_Timer.After(5, ns.Guard("snapshot", State.Snapshot))
	C_Timer.NewTicker(120, function() ns.Safe("snapshot", State.Snapshot) end)
end)
ns:On("PLAYER_MONEY", SnapSoon)
ns:On("BAG_UPDATE_DELAYED", SnapSoon)
