-- ClaudeGuide: reads player state (quests, professions, xp, bags) and keeps a
-- snapshot in ClaudeGuideCharDB.snapshot so Claude Code can read it from
-- WTF\...\SavedVariables\ClaudeGuide.lua after a /reload or logout.
local _, ns = ...

local State = {}
ns.State = State

-- Quest log ------------------------------------------------------------------
-- Works with the modern C_QuestLog API and falls back to the classic globals.
function State.Quests()
	local out = {}
	if C_QuestLog and C_QuestLog.GetInfo and C_QuestLog.GetNumQuestLogEntries then
		local n = C_QuestLog.GetNumQuestLogEntries()
		for i = 1, n do
			local info = C_QuestLog.GetInfo(i)
			if info and not info.isHeader and not info.isHidden and info.questID and info.questID > 0 then
				local q = { id = info.questID, title = info.title, level = info.level, objectives = {} }
				q.complete = C_QuestLog.IsComplete and C_QuestLog.IsComplete(info.questID) or false
				q.xp = GetQuestLogRewardXP and GetQuestLogRewardXP(info.questID) or nil
				local objs = C_QuestLog.GetQuestObjectives and C_QuestLog.GetQuestObjectives(info.questID)
				for _, o in ipairs(objs or {}) do
					q.objectives[#q.objectives + 1] = { text = o.text, done = o.finished, have = o.numFulfilled, need = o.numRequired }
				end
				out[#out + 1] = q
			end
		end
	elseif GetNumQuestLogEntries and GetQuestLogTitle then
		local n = GetNumQuestLogEntries()
		for i = 1, n do
			local title, level, _, isHeader, _, isComplete, _, questID = GetQuestLogTitle(i)
			if title and not isHeader and questID then
				local q = { id = questID, title = title, level = level, complete = isComplete == 1, objectives = {} }
				for j = 1, (GetNumQuestLeaderBoards(i) or 0) do
					local text, _, finished = GetQuestLogLeaderBoard(j, i)
					q.objectives[#q.objectives + 1] = { text = text, done = finished }
				end
				out[#out + 1] = q
			end
		end
	end
	return out
end

-- Professions ------------------------------------------------------------------
function State.Professions()
	local out = {}
	if GetNumSkillLines and GetSkillLineInfo then
		for i = 1, GetNumSkillLines() do
			local name, isHeader, _, rank, _, _, maxRank = GetSkillLineInfo(i)
			if name and not isHeader and maxRank and maxRank > 1 then
				out[name] = { rank = rank, max = maxRank }
			end
		end
	end
	if next(out) == nil and GetProfessions and GetProfessionInfo then
		for _, idx in pairs({ GetProfessions() }) do
			if idx then
				local name, _, rank, maxRank = GetProfessionInfo(idx)
				if name then out[name] = { rank = rank, max = maxRank } end
			end
		end
	end
	return out
end

function State.Skill(name)
	local p = State.Professions()[name]
	return p and p.rank, p and p.max
end

-- Bags -------------------------------------------------------------------------
local GetNumSlots = (C_Container and C_Container.GetContainerNumSlots) or _G.GetContainerNumSlots
local GetNumFree  = (C_Container and C_Container.GetContainerNumFreeSlots) or _G.GetContainerNumFreeSlots

function State.BagSpace()
	local free, total = 0, 0
	for bag = 0, 4 do
		local slots = GetNumSlots and GetNumSlots(bag) or 0
		total = total + slots
		local f = GetNumFree and GetNumFree(bag)
		free = free + (f or 0)
	end
	return free, total
end

-- Item in bag slot -> itemID, count, link (works with both container APIs)
function State.BagItem(bag, slot)
	if C_Container and C_Container.GetContainerItemInfo then
		local info = C_Container.GetContainerItemInfo(bag, slot)
		if info then return info.itemID, info.stackCount, info.hyperlink, info.isBound end
	elseif _G.GetContainerItemInfo then
		local _, count, _, _, _, _, link, _, _, itemID = _G.GetContainerItemInfo(bag, slot)
		return itemID, count, link
	end
end

function State.EachBagItem(fn)
	for bag = 0, 4 do
		for slot = 1, (GetNumSlots and GetNumSlots(bag) or 0) do
			local itemID, count, link, bound = State.BagItem(bag, slot)
			if itemID then fn(bag, slot, itemID, count or 1, link, bound) end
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

function State.Talents()
	local okT, t = pcall(TraitTalents)
	if okT and #t > 0 then return t end
	local out = {}
	if not (GetNumTalentTabs and GetNumTalents and GetTalentInfo) then return out end
	for tab = 1, GetNumTalentTabs() do
		for i = 1, (GetNumTalents(tab) or 0) do
			local ok, name, _, tier, _, rank, maxRank = pcall(GetTalentInfo, tab, i)
			if ok and name and rank and rank > 0 then
				out[#out + 1] = ("%s %d/%d (tab %d, row %s)"):format(name, rank, maxRank or 0, tab, tostring(tier))
			end
		end
	end
	return out
end

-- Which talent functions exist in this client (Forever's talent API is unconfirmed;
-- Claude reads this from the snapshot to pick the right one).
function State.TalentApi()
	local found = {}
	local function has(path, v) if v ~= nil then found[#found + 1] = path end end
	has("GetNumTalentTabs", _G.GetNumTalentTabs); has("GetNumTalents", _G.GetNumTalents)
	has("GetTalentInfo", _G.GetTalentInfo); has("GetTalentTabInfo", _G.GetTalentTabInfo)
	has("GetUnspentTalentPoints", _G.GetUnspentTalentPoints); has("UnitCharacterPoints", _G.UnitCharacterPoints)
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
	if SB and SB.GetNumSpellBookSkillLines and SB.GetSpellBookSkillLineInfo and SB.GetSpellBookItemInfo then
		local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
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
	if not (GetNumSpellTabs and GetSpellTabInfo and GetSpellBookItemName) then return out end
	for tab = 1, GetNumSpellTabs() do
		local _, _, offset, num = GetSpellTabInfo(tab)
		for slot = (offset or 0) + 1, (offset or 0) + (num or 0) do
			local ok, name, sub = pcall(GetSpellBookItemName, slot, "spell")
			if ok and name then out[#out + 1] = (sub and sub ~= "") and (name .. " (" .. sub .. ")") or name end
		end
	end
	return out
end

-- Bag contents with values (for Claude's bag / profession / AH planning) ------------
function State.Bags()
	local byID = {}
	local GetInfo = (C_Item and C_Item.GetItemInfo) or _G.GetItemInfo
	local ah = _G.Auctionator and _G.Auctionator.API and _G.Auctionator.API.v1
	State.EachBagItem(function(bag, _, itemID, count, link, bound)
		local e = byID[itemID]
		if not e then
			local name, _, quality, ilvl, reqLevel, class, subclass, _, equipLoc, _, sellPrice = GetInfo(link or itemID)
			e = { id = itemID, name = name or (link and link:match("%[(.-)%]")), count = 0, quality = quality,
				ilvl = ilvl, req = reqLevel, type = class, subtype = subclass, slot = equipLoc ~= "" and equipLoc or nil,
				vendor = sellPrice, bound = bound or nil, bags = {} }
			if ah and ah.GetAuctionPriceByItemID then
				local ok, p = pcall(ah.GetAuctionPriceByItemID, "ClaudeGuide", itemID)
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

-- Snapshot for Claude Code ---------------------------------------------------------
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
			local ilvl
			if C_Item and C_Item.GetDetailedItemLevelInfo then ilvl = C_Item.GetDetailedItemLevelInfo(link) end
			local _, _, quality = (C_Item and C_Item.GetItemInfo or GetItemInfo)(link)
			out[#out + 1] = { slot = slot, id = id, name = name, ilvl = ilvl, quality = quality,
				durability = (function() local c, m = GetInventoryItemDurability(slot) return c and m and m > 0 and math.floor(c / m * 100) or nil end)() }
		end
	end
	return out
end

function State.Reputation()
	local out = {}
	local R = C_Reputation
	if R and R.GetNumFactions and R.GetFactionDataByIndex then
		for i = 1, R.GetNumFactions() do
			local f = R.GetFactionDataByIndex(i)
			if f and not f.isHeader and f.name then
				out[#out + 1] = { name = f.name, standing = f.reaction, value = f.currentStanding, min = f.currentReactionThreshold, max = f.nextReactionThreshold }
			end
		end
	elseif GetNumFactions and GetFactionInfo then
		for i = 1, GetNumFactions() do
			local name, _, standing, min, max, value, _, _, isHeader = GetFactionInfo(i)
			if name and not isHeader then out[#out + 1] = { name = name, standing = standing, value = value, min = min, max = max } end
		end
	end
	return out
end

function State.Profile()
	local raceName = UnitRace("player")
	return {
		raceName = raceName, -- localized name, matches the quest data's race lists ("Human", "High Order Skyborne"...)
		hearth = GetBindLocation and GetBindLocation() or nil,
		completed = State.CompletedQuests(),
		gear = State.Gear(),
		reputation = State.Reputation(),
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
		money = GetMoney(), zone = GetZoneText(), subzone = GetSubZoneText(),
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
		profile = (function() local ok, p = pcall(State.Profile) return ok and p or { error = tostring(p) } end)(),
		addon = ns.version,
	}
	ns.char.snapshot = s
	return s
end

-- Event log Claude Code reads --------------------------------------------------------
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
local pendingSnap = false
local function SnapSoon()
	if pendingSnap then return end
	pendingSnap = true
	C_Timer.After(3, function() pendingSnap = false ns.Safe("snapshot", State.Snapshot) end)
end
ns:On("CG_READY", function()
	C_Timer.After(5, State.Snapshot)
	C_Timer.NewTicker(120, function() ns.Safe("snapshot", State.Snapshot) end)
end)
ns:On("PLAYER_MONEY", SnapSoon)
ns:On("BAG_UPDATE_DELAYED", SnapSoon)
