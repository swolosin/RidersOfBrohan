-- A thin info bar: gold · bags · durability · fps/ms · time, plus XP while levelling,
-- ammo for hunters and soul shards for warlocks. Read-only, no combat concerns.
local _, ns = ...
local IB = ns:NewModule("InfoBar", 30)
ns.InfoBar = IB
local Settings, Style = ns.Settings, ns.Style
local D = Settings.Define

D("infobar.enabled", { default = true, type = "boolean", basic = true, label = "Info bar", module = "InfoBar" })
D("infobar.xp", { default = true, type = "boolean", label = "XP and rested", module = "InfoBar" })
D("infobar.ammo", { default = false, type = "boolean", label = "Ammo count", module = "InfoBar" })
D("infobar.shards", { default = false, type = "boolean", label = "Soul shards", module = "InfoBar" })
D("infobar.clock24", { default = true, type = "boolean", label = "24-hour clock", module = "InfoBar" })

local function Money(c)
	c = c or 0
	local g, s = math.floor(c / 10000), math.floor(c / 100) % 100
	return g > 0 and ("%d|cffd7b74ag|r %d|cffc0c0c0s|r"):format(g, s) or ("%d|cffc0c0c0s|r"):format(s)
end
IB.Money = Money

-- Pure parts (tested) -----------------------------------------------------------------------
function IB.Bags()
	local free, total = 0, 0
	local C = C_Container
	for bag = 0, 4 do
		local n = C and C.GetContainerNumSlots(bag) or 0
		total = total + n
		free = free + (C and C.GetContainerNumFreeSlots(bag) or 0)
	end
	return free, total
end

function IB.Durability()
	local low
	for slot = 1, 18 do
		local cur, max = GetInventoryItemDurability(slot)
		if cur and max and max > 0 then
			local p = cur / max
			if not low or p < low then low = p end
		end
	end
	return low and math.floor(low * 100 + 0.5) or nil
end

function IB.CountItems(match)
	local n = 0
	local C = C_Container
	if not C then return 0 end
	for bag = 0, 4 do
		for slot = 1, C.GetContainerNumSlots(bag) do
			local info = C.GetContainerItemInfo(bag, slot)
			if info and match(info) then n = n + (info.stackCount or 1) end
		end
	end
	return n
end

function IB.Segments()
	local out = { Money(GetMoney()) }
	local free, total = IB.Bags()
	out[#out + 1] = ("Bags %d/%d"):format(total - free, total)
	local d = IB.Durability()
	if d then out[#out + 1] = (d < 25 and "|cffff4040" or d < 50 and "|cffffd040" or "") .. ("Armor %d%%"):format(d) .. ((d < 50) and "|r" or "") end
	if Settings.Get("infobar.xp") and UnitLevel("player") < (GetMaxPlayerLevel and GetMaxPlayerLevel() or 60) then
		local xp, max = UnitXP("player"), UnitXPMax("player")
		local rested = GetXPExhaustion() or 0
		if max and max > 0 then
			out[#out + 1] = ("XP %d%%%s"):format(math.floor(xp / max * 100), rested > 0 and (" |cff4fc3f7+%d%%|r"):format(math.floor(rested / max * 100)) or "")
		end
	end
	if Settings.Get("infobar.ammo") then
		local slot = 0
		local id = GetInventoryItemID and GetInventoryItemID("player", slot)
		local n = id and GetInventoryItemCount("player", slot) or 0
		out[#out + 1] = ("Ammo %d"):format(n or 0)
	end
	if Settings.Get("infobar.shards") then
		out[#out + 1] = ("Shards %d"):format(IB.CountItems(function(i) return i.itemID == 6265 end))
	end
	local fps = GetFramerate and math.floor(GetFramerate()) or 0
	local _, _, home, world = GetNetStats()
	out[#out + 1] = ("%d fps  %d ms"):format(fps, math.max(home or 0, world or 0))
	out[#out + 1] = date(Settings.Get("infobar.clock24") and "%H:%M" or "%I:%M %p")
	return out
end

-- Frame -------------------------------------------------------------------------------------
function IB:Enabled() return Settings.Get("infobar.enabled") end

function IB:Init()
	local f = CreateFrame("Frame", "ROBUI_InfoBar", UIParent)
	f:SetSize(520, 20)
	Style.Panel(f, { alpha = 0.75 })
	f.text = Style.Text(f, 11)
	f.text:SetPoint("CENTER")
	IB.frame = f
	ns.Movers.Register("infobar", f, "BOTTOM,0,2", "Info bar")
	local t = 0
	f:SetScript("OnUpdate", function(_, el)
		t = t + el
		if t < 1 then return end
		t = 0
		f.text:SetText(table.concat(IB.Segments(), "   ·   "))
	end)
end

function IB:Refresh() end
