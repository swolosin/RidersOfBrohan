-- RidersOfBrohan: auction house helper. Does the maths, fills in the form, and stops there.
-- At the AH a small "Worth selling" list shows what beats the vendor after the AH cut. Click a row:
-- Blizzard's own sell window opens with that item, the whole quantity and a sensible price filled in.
-- YOU press Blizzard's "Create Auction" button. Nothing here posts, buys, bids or cancels: that
-- would be botting (see AGENTS.md).
local _, ns = ...

local AH = {}
ns.Auction = AH

local CALLER = "RidersOfBrohan"
local CUT = 0.95        -- the house keeps 5%
local MIN_GAIN = 500    -- worth a click only if it beats the vendor by 5 silver in total
local MAX_ROWS = 12

local herbSet = {}
for _, e in ipairs(ns.Herbs) do herbSet[e[1]] = true end

-- Prices ------------------------------------------------------------------------------------
local function API() return _G.Auctionator and _G.Auctionator.API and _G.Auctionator.API.v1 end

local function TSM(source, link)
	local tsm = _G.TSM_API
	if not (tsm and tsm.GetCustomPriceValue and tsm.ToItemString) then return nil end
	local ok, itemString = pcall(tsm.ToItemString, link)
	if not ok or not itemString then return nil end
	local ok2, v = pcall(tsm.GetCustomPriceValue, source, itemString)
	return ok2 and v or nil
end

-- What to ask for one item. lowest = cheapest listing now, market = the usual price (either may be nil).
-- Match the cheapest listing, but don't follow a silly one: never below 70% or above 150% of market.
-- Pure function, tested.
function AH.SafePrice(lowest, market)
	if not lowest or lowest <= 0 then return market end
	if not market or market <= 0 then return lowest end
	return math.floor(math.max(market * 0.7, math.min(market * 1.5, lowest)) + 0.5)
end

-- price, market
local function Price(link)
	local market = TSM("dbmarket", link)
	local p = AH.SafePrice(TSM("dbminbuyout", link), market)
	if p then return p, market end
	local api = API()
	if not (api and api.GetAuctionPriceByItemLink) then return nil end
	local ok, ap = pcall(api.GetAuctionPriceByItemLink, CALLER, link)
	return ok and ap or nil
end

-- Copper gained over selling the lot to a vendor, or nil when it isn't worth posting. Pure, tested.
function AH.Gain(price, vendor, count)
	local gain = math.floor((price * CUT - (vendor or 0)) * count)
	if price * CUT > (vendor or 0) * 1.1 and gain >= MIN_GAIN then return gain end
end

-- AH gain for a stack over the vendor (nil without TSM/Auctionator prices or when not worth it)
function AH.GainFor(link, vendor, count)
	if not link then return nil end
	local ok, price = pcall(Price, link)
	if not ok or not price then return nil end
	return AH.Gain(price, vendor, count or 1)
end

-- What to sell ------------------------------------------------------------------------------
-- items the quest log or the plan still needs
local function QuestItems()
	local QD, need = ns.QuestData, {}
	if not (QD and QD.Ready()) then return need end
	local ids = {}
	for id in pairs(QD.InLog()) do ids[id] = true end
	for id in pairs(ns.Focus and ns.Focus.PlanQuests() or {}) do ids[id] = true end
	for id in pairs(ids) do
		local q = QD.Quest(id)
		for _, it in ipairs(q and q.it or {}) do need[it[1]] = true end
	end
	return need
end

-- list of { id, name, link, count, price, market, vendor, gain, keep = reason }, best first
function AH.Suggestions()
	local byID, list = {}, {}
	local need, alchemy = QuestItems(), ns.State.Skill("Alchemy")
	local GetInfo = C_Item.GetItemInfo
	ns.State.EachBagItem(function(_, _, itemID, count, link, bound)
		if not link or bound then return end
		if byID[link] then byID[link].count = byID[link].count + count return end
		local name, _, quality, _, _, _, _, _, _, _, vendor = GetInfo(link)
		if not name or (quality or 0) < 1 then return end
		local price, market = Price(link)
		local plan = ns.SellPlan and ns.SellPlan[itemID] or {}
		if not price then price = plan.post end
		if not price or plan.vendor then return end
		byID[link] = { id = itemID, name = name, link = link, count = count, price = price, market = market, vendor = vendor or 0,
			keep = need[itemID] and "a quest needs it" or plan.keep and (plan.note or "your plan says keep")
				or alchemy and herbSet[name] and "you have Alchemy" or nil }
	end)
	for _, e in pairs(byID) do
		e.gain = AH.Gain(e.price, e.vendor, e.count)
		if e.gain then list[#list + 1] = e end
	end
	table.sort(list, function(a, b)
		if (a.keep == nil) ~= (b.keep == nil) then return a.keep == nil end
		if a.gain ~= b.gain then return a.gain > b.gain end
		return a.name < b.name
	end)
	return list
end

-- /rob ah
function AH.Report()
	if not API() and not _G.TSM_API then
		ns.Print("Auction advice needs |cffffd100TradeSkillMaster|r or |cffffd100Auctionator|r for the prices.")
		return
	end
	local list, sum = AH.Suggestions(), 0
	if #list == 0 then ns.Print("Nothing in your bags is worth posting: a vendor pays about the same.") return end
	ns.Print("|cffffd100Worth selling on the auction house:|r")
	for i = 1, math.min(MAX_ROWS, #list) do
		local e = list[i]
		if not e.keep then sum = sum + math.floor(e.price * CUT) * e.count end
		ns.Print(("  %s x%d at %s each%s"):format(e.link, e.count, ns.Money(e.price), e.keep and (" |cff66ccff(keep: " .. e.keep .. ")|r") or ""))
	end
	ns.Print(("About %s after the AH cut. At the auction house, click an item in my list and I fill in the form."):format(ns.Money(sum)))
end

-- Filling in Blizzard's sell window ------------------------------------------------------------
-- Blizzard's window is there and on screen (TSM can hide it behind its own)
local function Window()
	local f = _G.AuctionHouseFrame
	if not (f and f.SetPostItem and f:IsVisible()) then return nil end
	local left = f:GetLeft()
	return left and left >= 0 and left < UIParent:GetWidth() and f or nil
end

local function FindInBags(link)
	local bag, slot
	ns.State.EachBagItem(function(b, s, _, _, l, bound)
		if not bag and l == link and not bound then bag, slot = b, s end
	end)
	return bag, slot
end

local filled -- the item we last filled in, until its live price has been checked

local function SetPrice(sell, price)
	if not C_AuctionHouse.SupportsCopperValues() then price = math.max(100, math.floor(price / 100) * 100) end
	sell.PriceInput:SetAmount(price)
	sell:UpdatePostState()
	return sell.PriceInput:GetAmount()
end

local function SellFrame(f, itemID)
	for _, sell in ipairs({ f.CommoditiesSellFrame, f.ItemSellFrame }) do
		local loc = sell:GetItem()
		if loc and loc:IsValid() and C_Item.GetItemID(loc) == itemID then return sell end
	end
end

local function Apply(e, tries)
	local f = Window()
	if not f or filled ~= e then return end
	local sell = SellFrame(f, e.id)
	if not sell then -- the game is still working out what kind of item this is
		if tries > 0 then C_Timer.After(0.2, function() ns.Safe("auction fill", Apply, e, tries - 1) end) end
		return
	end
	sell.QuantityInput:SetQuantity(math.min(e.count, sell:GetMaxQuantity()))
	e.shown = SetPrice(sell, e.price)
end

function AH.Fill(e)
	local f = Window()
	if not f then ns.Print("Open the normal auction window first (in TSM: |cffffd100Switch to WoW UI|r).") return end
	local bag, slot = FindInBags(e.link)
	if not bag then return end
	filled, e.shown = e, nil
	f:SetPostItem(ItemLocation:CreateFromBagAndSlot(bag, slot))
	Apply(e, 10)
end

-- The window just loaded the real listings: use the cheapest one, unless you changed the price yourself
ns:On("COMMODITY_SEARCH_RESULTS_UPDATED", function(_, itemID)
	local e, f = filled, Window()
	if not (e and f and itemID == e.id and e.shown) then return end
	local sell = SellFrame(f, e.id)
	local info = C_AuctionHouse.GetCommoditySearchResultInfo(itemID, 1)
	if sell and info and sell.PriceInput:GetAmount() == e.shown then SetPrice(sell, AH.SafePrice(info.unitPrice, e.market)) end
	filled = nil
end)

-- The list next to the auction house -----------------------------------------------------------
local panel, open, closed

local function Build()
	panel = CreateFrame("Frame", "RidersOfBrohanAuction", UIParent)
	panel:SetSize(290, 60)
	panel:SetFrameStrata("HIGH")
	panel:SetClampedToScreen(true)
	panel:EnableMouse(true)
	local bg = panel:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	bg:SetColorTexture(0.05, 0.05, 0.06, 0.92)
	local title = panel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	title:SetPoint("TOPLEFT", 10, -9)
	title:SetText("Worth selling")
	panel.hint = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
	panel.hint:SetPoint("BOTTOMLEFT", 10, 9)
	panel.hint:SetText("Click an item, check the price, press Create Auction.")
	local x = CreateFrame("Button", nil, panel, "UIPanelCloseButton")
	x:SetPoint("TOPRIGHT", 2, 2)
	x:SetScript("OnClick", function() closed = true panel:Hide() end)
	panel.rows = {}
end

local function Row(i)
	local r = panel.rows[i]
	if r then return r end
	r = CreateFrame("Button", nil, panel)
	r:SetSize(274, 20)
	r:SetPoint("TOPLEFT", 8, -30 - (i - 1) * 21)
	local hl = r:CreateTexture(nil, "HIGHLIGHT")
	hl:SetAllPoints()
	hl:SetColorTexture(1, 1, 1, 0.08)
	r.right = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	r.right:SetPoint("RIGHT", -2, 0)
	r.left = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	r.left:SetPoint("LEFT", 2, 0)
	r.left:SetPoint("RIGHT", r.right, "LEFT", -6, 0)
	r.left:SetJustifyH("LEFT")
	r.left:SetWordWrap(false)
	r:SetScript("OnClick", function(self) ns.Safe("auction fill", AH.Fill, self.item) end)
	r:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
		GameTooltip:SetHyperlink(self.item.link)
		if self.item.keep then GameTooltip:AddLine("Better keep it: " .. self.item.keep, 0.4, 0.8, 1) end
		GameTooltip:AddLine(("%s more than a vendor pays"):format(ns.Money(self.item.gain)), 0.6, 0.9, 0.6)
		GameTooltip:Show()
	end)
	r:SetScript("OnLeave", function() GameTooltip:Hide() end)
	panel.rows[i] = r
	return r
end

function AH.Refresh()
	local f = open and not closed and Window()
	local list = f and AH.Suggestions() or {}
	if #list == 0 then
		if panel then panel:Hide() end
		return 0
	end
	if not panel then Build() end
	panel:ClearAllPoints()
	panel:SetPoint("TOPLEFT", f, "TOPRIGHT", 6, 0)
	local n = math.min(MAX_ROWS, #list)
	for i = 1, n do
		local r, e = Row(i), list[i]
		r.item = e
		r.left:SetText(("%s x%d"):format(e.link, e.count))
		r.right:SetText(e.keep and "|cff66ccffkeep|r" or ns.Money(e.price))
		r:Show()
	end
	for i = n + 1, #panel.rows do panel.rows[i]:Hide() end
	panel:SetHeight(30 + n * 21 + 28)
	panel:Show()
	return n
end

local function Watch() -- TSM can swap windows at any time
	if not open then return end
	ns.Safe("auction list", AH.Refresh)
	C_Timer.After(1.5, ns.Guard("auction list", Watch))
end

ns:On("AUCTION_HOUSE_SHOW", function()
	if open then return end
	open, closed = true, false
	C_Timer.After(0.5, ns.Guard("auction list", Watch))
end)
ns:On("AUCTION_HOUSE_CLOSED", function()
	open, filled = false, nil
	if panel then panel:Hide() end
end)

-- Grey items at a vendor ---------------------------------------------------------------------
local function VendorReport()
	local n, value = 0, 0
	local GetInfo = C_Item.GetItemInfo
	ns.State.EachBagItem(function(_, _, _, count, link)
		local _, _, quality, _, _, _, _, _, _, _, vendor = GetInfo(link)
		if quality == 0 and (vendor or 0) > 0 then n, value = n + count, value + vendor * count end
	end)
	if n > 0 then
		ns.Say(("You have %d grey items worth %s - sell them here (right-click each, or turn on Leatrix Plus auto-sell junk)."):format(n, ns.Money(value)), "greys")
	end
end

ns:On("MERCHANT_SHOW", function()
	-- auto-sell (Automation.lua) is selling the greys right now: nothing to tell. Shift = manual visit.
	local autoSelling = ns.db.enabled and ns.db.autoSell and not (IsShiftKeyDown and IsShiftKeyDown())
	if autoSelling or not ns.Active() then return end
	C_Timer.After(0.5, ns.Guard("vendor report", VendorReport))
end)
