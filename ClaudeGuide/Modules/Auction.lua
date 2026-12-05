-- ClaudeGuide: auction / vendor ADVICE.
-- Posting an auction requires a real click (Blizzard marks AH posting as a
-- hardware-event action), and fully automated selling is botting under the ToS,
-- so this module never posts. It tells you WHAT is worth posting and for how much,
-- using Auctionator's price database; you post with Auctionator's one-click Selling tab.
local _, ns = ...

local AH = {}
ns.Auction = AH

local CALLER = "ClaudeGuide"
local herbSet = {}
for _, e in ipairs(ns.Herbs) do herbSet[e[1]] = true end

local function API() return _G.Auctionator and _G.Auctionator.API and _G.Auctionator.API.v1 end

-- TSM (desktop-app hourly data) first: lowest current buyout, else realm market value.
local function TSMPrice(link)
	local tsm = _G.TSM_API
	if not (tsm and tsm.GetCustomPriceValue and tsm.ToItemString) then return nil end
	local ok, itemString = pcall(tsm.ToItemString, link)
	if not ok or not itemString then return nil end
	local ok2, v = pcall(tsm.GetCustomPriceValue, "first(dbminbuyout, dbmarket)", itemString)
	return ok2 and v or nil
end

local function Price(link)
	local p = TSMPrice(link)
	if p then return p end
	local api = API()
	if not (api and api.GetAuctionPriceByItemLink) then return nil end
	local ok, ap = pcall(api.GetAuctionPriceByItemLink, CALLER, link)
	return ok and ap or nil
end

local function Age(link)
	local api = API()
	if not (api and api.GetAuctionAgeByItemLink) then return nil end
	local ok, a = pcall(api.GetAuctionAgeByItemLink, CALLER, link)
	return ok and a or nil
end

local function ItemInfo(link)
	local GetInfo = (C_Item and C_Item.GetItemInfo) or _G.GetItemInfo
	local name, _, quality, _, _, _, _, _, _, _, sellPrice = GetInfo(link)
	return name, quality, sellPrice or 0
end

-- Build sell suggestions from the bags
function AH.Suggestions()
	local out, oldest = {}, 0
	local alchemy = ns.State.Skill("Alchemy")
	ns.State.EachBagItem(function(_, _, _, count, link, bound)
		if not link or bound then return end
		local name, quality, vendor = ItemInfo(link)
		if not name or (quality or 0) < 1 then return end
		local price = Price(link)
		if not price or price < 500 then return end
		if price < vendor * 1.3 then return end
		local keep = alchemy and herbSet[name]
		local key = name
		local e = out[key]
		if not e then
			e = { name = name, link = link, price = price, vendor = vendor, count = 0, keep = keep }
			out[key] = e
		end
		e.count = e.count + count
		local age = Age(link)
		if age and age > oldest then oldest = age end
	end)
	local list = {}
	for _, e in pairs(out) do e.total = e.price * e.count list[#list + 1] = e end
	table.sort(list, function(a, b) return a.total > b.total end)
	return list, oldest
end

-- Claude's sell plan (ns.SellPlan in Data\ClaudeNotes.lua): itemID -> { post = copper each, note }
local function PlanReport()
	local plan = ns.SellPlan
	if not plan then return false end
	local lines, total = {}, 0
	ns.State.EachBagItem(function(_, _, itemID, count, link)
		local p = plan[itemID]
		if p and not p.seen then
			p.seen = true
			local n = 0
			ns.State.EachBagItem(function(_, _, id2, c2) if id2 == itemID then n = n + c2 end end)
			if p.post then
				total = total + p.post * n
				lines[#lines + 1] = ("  POST %s x%d at |cffffd100%s|r each%s"):format(link, n, ns.Money(p.post), p.note and (" - " .. p.note) or "")
			elseif p.vendor then
				lines[#lines + 1] = ("  VENDOR %s x%d%s"):format(link, n, p.note and (" - " .. p.note) or "")
			elseif p.keep then
				lines[#lines + 1] = ("  KEEP %s%s"):format(link, p.note and (" - " .. p.note) or "")
			end
		end
	end)
	for _, p in pairs(plan) do p.seen = nil end
	if #lines == 0 then return false end
	ns.Print("|cffd97757Claude's sell plan|r (TSM prices):")
	for _, l in ipairs(lines) do ns.Print(l) end
	ns.Print(("About %s if it all sells. Post with TSM / Auctionator's Selling tab - one click each."):format(ns.Money(total)))
	return true
end

function AH.Report(atAH)
	if PlanReport() then return end
	if not API() and not _G.TSM_API then
		ns.Print("Auction advice needs |cffffd100Auctionator|r enabled (it holds the price data).")
		return
	end
	local list, oldest = AH.Suggestions()
	if #list == 0 then
		ns.Print("Nothing in your bags is worth more on the AH than at a vendor (per Auctionator's last scan).")
		if atAH then ns.Print("Tip: run a Full Scan in Auctionator now and then so my price advice stays current.") end
		return
	end
	local sum = 0
	ns.Print("|cffffd100Worth posting|r (Auctionator prices):")
	for i = 1, math.min(8, #list) do
		local e = list[i]
		sum = sum + (e.keep and 0 or e.total)
		local tag = e.keep and " |cff66ccff(keep - you have Alchemy)|r" or ""
		ns.Print(("  %s x%d - ~%s each, vendor %s%s"):format(e.link, e.count, ns.Money(e.price), ns.Money(e.vendor), tag))
	end
	ns.Print(("About %s total. Post them from Auctionator's |cffffd100Selling|r tab - one click each."):format(ns.Money(sum)))
	if oldest and oldest > 3 then
		ns.Print(("Some prices are %d days old - a fresh Auctionator scan would help."):format(oldest))
	end
end

-- Grey items at a vendor
local function VendorReport()
	local n, value = 0, 0
	ns.State.EachBagItem(function(_, _, _, count, link)
		local _, quality, vendor = ItemInfo(link)
		if quality == 0 and vendor > 0 then n, value = n + count, value + vendor * count end
	end)
	if n > 0 then
		ns.Say(("You have %d grey items worth %s - sell them here (right-click each, or turn on Leatrix Plus auto-sell junk)."):format(n, ns.Money(value)), "greys")
	end
end

ns:On("AUCTION_HOUSE_SHOW", function() C_Timer.After(1, function() AH.Report(true) end) end)
ns:On("MERCHANT_SHOW", function() C_Timer.After(0.5, VendorReport) end)
