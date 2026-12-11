-- RidersOfBrohan: the window chores Blizzard allows addons to do (same pattern as Leatrix Plus
-- and Questie): only after YOU open an NPC or vendor window. Never moves, targets, casts,
-- buys or posts. Hold Shift while opening a window to do it by hand.
--   quests: turn in, take the reward when there's no choice. Accepting is YOURS by default
--           (read the quest, click Accept); /rob autoaccept on brings back auto-accept.
--   vendor: sell grey items + items Claude's sell plan marks "vendor", then repair
local _, ns = ...
local Auto = {}
ns.Automation = Auto

local function On(key) return ns.db.enabled and ns.db[key] end
local function Manual() return IsShiftKeyDown and IsShiftKeyDown() end
local function Skip(id) return id and ns.SkipQuests and ns.SkipQuests[id] end
local function AutoAccept() return On("autoQuest") and ns.db.autoAccept end

local function XPText(xp) return (xp and xp > 0) and (" |cff00ff00+%s XP|r"):format(BreakUpLargeNumbers and BreakUpLargeNumbers(xp) or xp) or "" end

-- Quests --------------------------------------------------------------------------------
ns:On("QUEST_DETAIL", function()
	local id = GetQuestID and GetQuestID()
	local xp = GetRewardXP and GetRewardXP() or 0
	if Skip(id) then ns.Print(("Not on your plan (skip list): %s - accept by hand if you want it."):format(GetTitleText and GetTitleText() or id)) return end
	if not AutoAccept() or Manual() then return end
	ns.Print(("Accepted: %s%s"):format(GetTitleText and GetTitleText() or "?", XPText(xp)))
	AcceptQuest()
end)

ns:On("QUEST_PROGRESS", function()
	if not On("autoQuest") or Manual() then return end
	if IsQuestCompletable and IsQuestCompletable() then CompleteQuest() end
end)

ns:On("QUEST_COMPLETE", function()
	if not On("autoQuest") or Manual() then return end
	local n = GetNumQuestChoices and GetNumQuestChoices() or 0
	if n <= 1 then
		GetQuestReward(n)
		return
	end
	-- Several rewards: your call (gear matters). Point out the best vendor value.
	local bestI, bestV = nil, -1
	for i = 1, n do
		local link = GetQuestItemLink and GetQuestItemLink("choice", i)
		local price = link and C_Item and C_Item.GetItemInfo and select(11, C_Item.GetItemInfo(link)) or 0
		if (price or 0) > bestV then bestI, bestV = i, price or 0 end
	end
	if bestI then
		ns.Print(("Pick your reward. Best vendor value: %s (%s)."):format(GetQuestItemLink("choice", bestI) or bestI, ns.Money(bestV)))
	end
end)

-- NPC with several quests: turn in finished ones first, then take available ones.
ns:On("GOSSIP_SHOW", function()
	if not On("autoQuest") or Manual() or not C_GossipInfo then return end
	for _, q in ipairs(C_GossipInfo.GetActiveQuests and C_GossipInfo.GetActiveQuests() or {}) do
		if q.isComplete then return C_GossipInfo.SelectActiveQuest(q.questID) end
	end
	if not AutoAccept() then return end -- you pick which quest to read
	for _, q in ipairs(C_GossipInfo.GetAvailableQuests and C_GossipInfo.GetAvailableQuests() or {}) do
		if not Skip(q.questID) and not q.isTrivial then return C_GossipInfo.SelectAvailableQuest(q.questID) end
	end
end)

ns:On("QUEST_GREETING", function()
	if not On("autoQuest") or Manual() then return end
	for i = 1, (GetNumActiveQuests and GetNumActiveQuests() or 0) do
		local _, complete = GetActiveTitle(i)
		if complete then return SelectActiveQuest(i) end
	end
	if not AutoAccept() then return end
	for i = 1, (GetNumAvailableQuests and GetNumAvailableQuests() or 0) do
		local isTrivial, _, _, _, questID = GetAvailableQuestInfo(i)
		if not isTrivial and not Skip(questID) then return SelectAvailableQuest(i) end
	end
end)

-- Vendor ---------------------------------------------------------------------------------
local merchantOpen = false

function Auto.SellList()
	local list = {}
	ns.State.EachBagItem(function(bag, slot, itemID, count, link)
		local plan = ns.SellPlan and ns.SellPlan[itemID]
		local _, _, quality, _, _, _, _, _, _, _, price = C_Item.GetItemInfo(link or itemID)
		if price and price > 0 and (quality == 0 or (plan and plan.vendor)) then
			list[#list + 1] = { bag = bag, slot = slot, value = price * (count or 1), link = link }
		end
	end)
	return list
end

local function Repair()
	if not On("autoRepair") or not (CanMerchantRepair and CanMerchantRepair()) then return end
	local cost, can = GetRepairAllCost()
	if can and cost and cost > 0 and GetMoney() >= cost then
		RepairAllItems()
		ns.Print("Repaired for " .. ns.Money(cost) .. ".")
	end
end

ns:On("MERCHANT_SHOW", function()
	merchantOpen = true
	if Manual() then return end
	if not On("autoSell") then Repair() return end
	local list, i, total = Auto.SellList(), 0, 0
	local function Next()
		i = i + 1
		local e = list[i]
		if not e or not merchantOpen then
			if total > 0 then ns.Print(("Sold %d item(s) for %s."):format(i - 1, ns.Money(total))) end
			Repair()
			return
		end
		C_Container.UseContainerItem(e.bag, e.slot)
		total = total + e.value
		C_Timer.After(0.2, function() ns.Safe("autosell", Next) end)
	end
	Next()
end)
ns:On("MERCHANT_CLOSED", function() merchantOpen = false end)

-- Quest log XP, straight from the client ---------------------------------------------------
function Auto.QuestXP()
	local out = {}
	for _, q in ipairs(ns.State.Quests()) do
		local xp = GetQuestLogRewardXP and GetQuestLogRewardXP(q.id) or 0
		out[#out + 1] = { id = q.id, title = q.title, xp = xp, complete = q.complete }
	end
	table.sort(out, function(a, b) return a.xp > b.xp end)
	return out
end
