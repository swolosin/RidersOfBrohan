-- RidersOfBrohan: the window chores Blizzard allows addons to do (same pattern as Leatrix Plus
-- and Questie): only after YOU open an NPC or vendor window. Never moves, targets, casts,
-- buys or posts. Hold Shift while opening a window to do it by hand.
--   quests: turn in, take the reward when there's no choice. Accepting is YOURS by default
--           (read the quest, click Accept); /rob autoaccept on brings back auto-accept.
--   vendor: sell grey items + items Claude's sell plan marks "vendor", then repair. Never sells an
--           item a quest you hold needs, an item that starts a quest, a reagent your professions
--           can still level with (DB.KeepReason), or a plan-"vendor" item the AH pays clearly more for.
--   repeatable turn-ins (hand in 25 scales for reputation) are never automatic: only quests in your
--           log are completed for you.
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

-- Only quests already in your log. A quest the NPC offers and takes back in the same window is a
-- repeatable turn-in (reputation, cloth): it would eat items you may want, so it's yours to click.
function Auto.InLog(id)
	if not id or id == 0 then return false end
	return C_QuestLog.GetLogIndexForQuestID(id) ~= nil
end

ns:On("QUEST_PROGRESS", function()
	if not On("autoQuest") or Manual() then return end
	local id = GetQuestID and GetQuestID()
	if not Auto.InLog(id) then
		ns.Say(("%s isn't in your quest log (a repeatable hand-in?), so I left it to you."):format(GetTitleText and GetTitleText() or "This quest"), "repeat:" .. tostring(id))
		return
	end
	if IsQuestCompletable and IsQuestCompletable() then CompleteQuest() end
end)

ns:On("QUEST_COMPLETE", function()
	if not On("autoQuest") or Manual() then return end
	if not Auto.InLog(GetQuestID and GetQuestID()) then return end
	local n = GetNumQuestChoices and GetNumQuestChoices() or 0
	if n <= 1 then
		GetQuestReward(n)
		return
	end
	-- Several rewards: your call (gear matters). Point out the best vendor value.
	local bestI, bestV = nil, -1
	for i = 1, n do
		local link = GetQuestItemLink and GetQuestItemLink("choice", i)
		local price = link and select(11, C_Item.GetItemInfo(link)) or 0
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

-- What the keep rules need: profession skills, quest log, completed quests
function Auto.KeepContext()
	local QD, profs = ns.QuestData, {}
	for name, p in pairs(ns.State.Professions()) do profs[name] = p.rank end
	return { profs = profs, inLog = QD and QD.Ready() and QD.InLog() or {}, completed = QD and QD.Ready() and QD.Completed() or {} }
end

-- Pure given its inputs (tested): entries = { { itemID, count, quality, price, link, plan, ahGain } },
-- keep = function(itemID) -> kind, text. Returns sell list and kept list { link, why }.
function Auto.Decide(entries, keep)
	local sell, kept = {}, {}
	for _, e in ipairs(entries) do
		local wanted = e.price and e.price > 0 and (e.quality == 0 or (e.plan and e.plan.vendor))
		if wanted then
			local kind, why = keep and keep(e.itemID)
			if not kind and e.plan and e.plan.vendor and e.quality ~= 0 and e.ahGain then
				kind, why = "ah", ("the auction house pays about %s more"):format(ns.Money and ns.Money(e.ahGain) or tostring(e.ahGain))
			end
			if kind then kept[#kept + 1] = { link = e.link, itemID = e.itemID, why = why }
			else sell[#sell + 1] = { bag = e.bag, slot = e.slot, value = e.price * (e.count or 1), link = e.link } end
		end
	end
	return sell, kept
end

function Auto.SellList()
	local entries = {}
	ns.State.EachBagItem(function(bag, slot, itemID, count, link, _, locked)
		if locked then return end -- on the cursor, in a trade or mail: leave it alone
		local _, _, quality, _, _, _, _, _, _, _, price = C_Item.GetItemInfo(link or itemID)
		local plan = ns.SellPlan and ns.SellPlan[itemID]
		local ahGain = plan and plan.vendor and ns.Auction and ns.Auction.GainFor and ns.Auction.GainFor(link, price, count)
		entries[#entries + 1] = { bag = bag, slot = slot, itemID = itemID, count = count, link = link, quality = quality,
			price = price, plan = plan, ahGain = ahGain }
	end)
	local QD = ns.QuestData
	local DB = QD and QD.Ready() and QD.db.DB
	local ctx = DB and DB.KeepReason and Auto.KeepContext()
	return Auto.Decide(entries, ctx and function(id) return DB.KeepReason(id, ctx) end)
end

local function Repair()
	if not On("autoRepair") or not (CanMerchantRepair and CanMerchantRepair()) then return end
	local cost, can = GetRepairAllCost()
	if can and cost and cost > 0 and GetMoney() >= cost then
		RepairAllItems()
		ns.Print("Repaired for " .. ns.Money(cost) .. ".")
	end
end

local sellRun = 0 -- each vendor visit's sell chain; a reopened vendor starts a new one and ends the old
ns:On("MERCHANT_SHOW", function()
	merchantOpen = true
	sellRun = sellRun + 1
	local run = sellRun
	if Manual() then return end
	if not On("autoSell") then Repair() return end
	local list, kept = Auto.SellList()
	local i, total = 0, 0
	if #kept > 0 then
		local seen, parts = {}, {}
		for _, k in ipairs(kept) do
			if not seen[k.itemID] then seen[k.itemID] = true parts[#parts + 1] = ("%s (%s)"):format(k.link or k.itemID, k.why) end
		end
		ns.Say("Kept, not sold: " .. table.concat(parts, ", ", 1, math.min(#parts, 4)) .. (#parts > 4 and (" and %d more"):format(#parts - 4) or "") .. ".", "kept:" .. #parts)
	end
	local function Next()
		i = i + 1
		if run ~= sellRun then -- the vendor was closed and opened again: that visit sells the rest
			if total > 0 then ns.Print(("Sold %d item(s) for %s."):format(i - 1, ns.Money(total))) end
			return
		end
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
