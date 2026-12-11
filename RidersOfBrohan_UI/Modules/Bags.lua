-- One combined bag window: all bags in a single grid, quality borders, quest items marked,
-- search, sort (Blizzard's own SortBags), gold and free slots. Item buttons use Blizzard's
-- container item template, so clicking/using/selling/dragging behave exactly as normal.
-- OFF by default until tried in game: /robui set bags.enabled true, /reload.
local _, ns = ...
local BG = ns:NewModule("Bags", 33)
ns.Bags = BG
local Settings, Style = ns.Settings, ns.Style
local D = Settings.Define

D("bags.enabled", { default = false, type = "boolean", basic = true, label = "Combined bags", desc = "One bag window instead of Blizzard's (reload). Off until you've tried it.", module = "Bags" })
D("bags.size", { default = 34, type = "number", min = 24, max = 48, step = 1, basic = true, label = "Slot size", module = "Bags" })
D("bags.columns", { default = 12, type = "number", min = 6, max = 20, step = 1, basic = true, label = "Columns", module = "Bags" })

BG.BAGS = { 0, 1, 2, 3, 4 }
local C = C_Container

-- Pure part (tested): where slot n (1-based across all bags) goes in the grid
function BG.Cell(n, columns, size, gap)
	local i = n - 1
	return (i % columns) * (size + gap), -math.floor(i / columns) * (size + gap)
end

local f, holders, buttons = nil, {}, {}

local function UpdateSlot(b)
	local info = C.GetContainerItemInfo(b.bag, b.slot)
	if info then
		SetItemButtonTexture(b, info.iconFileID)
		SetItemButtonCount(b, info.stackCount)
		SetItemButtonDesaturated(b, info.isLocked)
		local q = info.quality
		local c = q and ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[q]
		local quest = C.GetContainerItemQuestInfo and C.GetContainerItemQuestInfo(b.bag, b.slot)
		if quest and (quest.isQuestItem or quest.questID) then Style.SetBorderColor(b, { 1, 0.82, 0.1 })
		elseif c and q > 1 then Style.SetBorderColor(b, { c.r, c.g, c.b })
		else Style.SetBorderColor(b, Style.colors.border) end
		b.Junk:SetShown(q == 0)
	else
		SetItemButtonTexture(b, nil)
		SetItemButtonCount(b, 0)
		Style.SetBorderColor(b, Style.colors.border)
		b.Junk:Hide()
	end
	local cd = b.Cooldown or _G[b:GetName() .. "Cooldown"]
	if cd and C.GetContainerItemCooldown then
		local start, dur, enable = C.GetContainerItemCooldown(b.bag, b.slot)
		if CooldownFrame_Set then CooldownFrame_Set(cd, start, dur, enable) end
	end
	if b.searchOverlay and info then b.searchOverlay:SetShown(info.isFiltered) end
end

local function Layout()
	local size = ns.Scale.Snap(Settings.Get("bags.size"))
	local cols = Settings.Get("bags.columns")
	local gap = ns.Scale.Snap(3)
	local n, free = 0, 0
	for _, bag in ipairs(BG.BAGS) do
		local slots = C.GetContainerNumSlots(bag)
		free = free + (C.GetContainerNumFreeSlots(bag) or 0)
		holders[bag] = holders[bag] or (function()
			local h = CreateFrame("Frame", "ROBUI_BagHolder" .. bag, f.grid)
			h:SetID(bag)
			h:SetAllPoints(f.grid)
			return h
		end)()
		buttons[bag] = buttons[bag] or {}
		for slot = 1, math.max(slots, #buttons[bag]) do
			local b = buttons[bag][slot]
			if slot <= slots then
				if not b then
					b = CreateFrame("ItemButton", "ROBUI_Bag" .. bag .. "Slot" .. slot, holders[bag], "ContainerFrameItemButtonTemplate")
					b:SetID(slot)
					b.bag, b.slot = bag, slot
					if b.NormalTexture then b.NormalTexture:SetAlpha(0) end
					if b.SetNormalTexture then b:SetNormalTexture(0) end
					if b.icon then Style.CropIcon(b.icon) end
					Style.Panel(b, { alpha = 1 })
					b.Junk = b:CreateTexture(nil, "OVERLAY")
					b.Junk:SetAtlas("bags-junkcoin")
					b.Junk:SetSize(12, 12)
					b.Junk:SetPoint("TOPLEFT", 2, -2)
					buttons[bag][slot] = b
				end
				n = n + 1
				local x, y = BG.Cell(n, cols, size, gap)
				b:SetSize(size, size)
				b:ClearAllPoints()
				b:SetPoint("TOPLEFT", f.grid, "TOPLEFT", x, y)
				b:Show()
				UpdateSlot(b)
			elseif b then
				b:Hide()
			end
		end
	end
	local rows = math.ceil(n / cols)
	f.grid:SetSize(cols * (size + gap) - gap, rows * (size + gap) - gap)
	f:SetSize(f.grid:GetWidth() + 20, f.grid:GetHeight() + 64)
	f.free:SetText(("%d free"):format(free))
	f.gold:SetText(GetMoneyString and GetMoneyString(GetMoney(), true) or tostring(GetMoney()))
end
BG.Layout = Layout

local function UpdateBag(bag)
	for _, b in ipairs(buttons[bag] or {}) do if b:IsShown() then UpdateSlot(b) end end
end

local function Build()
	f = CreateFrame("Frame", "ROBUI_Bags", UIParent)
	f:SetFrameStrata("HIGH")
	f:SetToplevel(true)
	f:EnableMouse(true)
	f:Hide()
	Style.Panel(f, { alpha = 0.95 })
	tinsert(UISpecialFrames, "ROBUI_Bags")
	f.grid = CreateFrame("Frame", nil, f)
	f.grid:SetPoint("TOPLEFT", 10, -36)
	local search = CreateFrame("EditBox", "ROBUI_BagSearch", f, "SearchBoxTemplate")
	search:SetSize(160, 20)
	search:SetPoint("TOPLEFT", 14, -8)
	search:HookScript("OnTextChanged", function(self) C.SetItemSearch(self:GetText()) end)
	local sort = CreateFrame("Button", nil, f)
	sort:SetSize(60, 20)
	sort:SetPoint("TOPRIGHT", -34, -8)
	Style.Panel(sort, { alpha = 1 })
	Style.HoverAccent(sort)
	local st = Style.Text(sort, 11)
	st:SetPoint("CENTER")
	st:SetText("Sort")
	sort:SetScript("OnClick", function() if not InCombatLockdown() and C.SortBags then C.SortBags() end end)
	local close = CreateFrame("Button", nil, f, "UIPanelCloseButtonNoScripts")
	close:SetPoint("TOPRIGHT", -2, -2)
	close:SetScript("OnClick", function() f:Hide() end)
	f.gold = Style.Text(f, 12)
	f.gold:SetPoint("BOTTOMRIGHT", -12, 9)
	f.free = Style.Text(f, 12)
	f.free:SetPoint("BOTTOMLEFT", 12, 9)
	ns.Movers.Register("bags", f, "BOTTOMRIGHT,-10,240", "Bags")
end

function BG.Open() if not f then Build() end Layout() f:Show() end
function BG.Close() if f then f:Hide() end end
function BG.Toggle() if f and f:IsShown() then BG.Close() else BG.Open() end end

function BG:Enabled() return Settings.Get("bags.enabled") and C_Container ~= nil end

function BG:Init()
	-- Blizzard's bag hotkeys and buttons open ours instead
	hooksecurefunc("ToggleAllBags", function() if ContainerFrameCombinedBags then ContainerFrameCombinedBags:Hide() end for i = 1, 13 do local cf = _G["ContainerFrame" .. i] if cf then cf:Hide() end end BG.Toggle() end)
	if OpenAllBags then hooksecurefunc("OpenAllBags", function() BG.Open() end) end
	if CloseAllBags then hooksecurefunc("CloseAllBags", function() BG.Close() end) end
	if ToggleBackpack then hooksecurefunc("ToggleBackpack", function() if ContainerFrameCombinedBags then ContainerFrameCombinedBags:Hide() end local cf = _G.ContainerFrame1 if cf then cf:Hide() end BG.Toggle() end) end
	ns:On("BAG_UPDATE", function(_, bag) if f and f:IsShown() then UpdateBag(bag) end end)
	ns:On("BAG_UPDATE_DELAYED", function() if f and f:IsShown() then Layout() end end)
	ns:On("ITEM_LOCK_CHANGED", function(_, bag, slot) if f and f:IsShown() and bag and buttons[bag] and buttons[bag][slot] then UpdateSlot(buttons[bag][slot]) end end)
	ns:On("BAG_UPDATE_COOLDOWN", function() if f and f:IsShown() then for _, bag in ipairs(BG.BAGS) do UpdateBag(bag) end end end)
	ns:On("INVENTORY_SEARCH_UPDATE", function() if f and f:IsShown() then for _, bag in ipairs(BG.BAGS) do UpdateBag(bag) end end end)
	ns:On("PLAYER_MONEY", function() if f and f:IsShown() then f.gold:SetText(GetMoneyString(GetMoney(), true)) end end)
	ns:On("MERCHANT_SHOW", BG.Open)
	ns:On("BANKFRAME_OPENED", BG.Open)
	ns:On("MAIL_SHOW", BG.Open)
end

function BG:Refresh() if f and f:IsShown() then Layout() end end
