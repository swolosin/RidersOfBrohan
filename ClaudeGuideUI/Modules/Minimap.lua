-- Square, flat minimap: Blizzard border/art hidden, mouse-wheel zoom, zone text + coords on hover,
-- Forever's extra compass/day-night art removed. Buttons stay (tracking, mail, calendar).
local _, ns = ...
local MM = ns:NewModule("Minimap", 31)
ns.Minimap = MM
local Settings, Style = ns.Settings, ns.Style
local D = Settings.Define

D("minimap.enabled", { default = true, type = "boolean", basic = true, label = "Square minimap", desc = "Reload to undo", module = "Minimap" })
D("minimap.size", { default = 190, type = "number", min = 120, max = 300, step = 2, basic = true, label = "Minimap size", module = "Minimap" })

function MM:Enabled() return Settings.Get("minimap.enabled") and Minimap ~= nil end

function MM:Init()
	local holder = CreateFrame("Frame", "CGUI_MinimapHolder", UIParent)
	MM.holder = holder
	Style.Panel(holder, { alpha = 1 })
	ns.SecureQueue.Run(function()
		Minimap:SetParent(holder)
		Minimap:ClearAllPoints()
		Minimap:SetPoint("TOPLEFT", ns.Scale.Snap(1), -ns.Scale.Snap(1))
		Minimap:SetPoint("BOTTOMRIGHT", -ns.Scale.Snap(1), ns.Scale.Snap(1))
		if Minimap.SetMaskTexture then Minimap:SetMaskTexture("Interface\\ChatFrame\\ChatFrameBackground") end
		local hidden = ns.hiddenParent or (function() local x = CreateFrame("Frame") x:Hide() ns.hiddenParent = x return x end)()
		for _, n in ipairs({ "MinimapBorder", "MinimapBorderTop", "MinimapNorthTag", "MinimapZoomIn", "MinimapZoomOut", "MiniMapWorldMapButton", "MinimapZoneTextButton", "MinimapToggleButton" }) do
			if _G[n] then _G[n]:SetParent(hidden) end
		end
		if MinimapCluster and MinimapCluster.BorderTop then MinimapCluster.BorderTop:SetParent(hidden) end
		for _, f in ipairs(ns.Forever.MinimapExtras()) do f:SetParent(hidden) end
	end, "minimap:setup")
	GetMinimapShape = function() return "SQUARE" end -- tells icon libraries where to put buttons
	Minimap:EnableMouseWheel(true)
	Minimap:SetScript("OnMouseWheel", function(self, d)
		local z = self:GetZoom() + (d > 0 and 1 or -1)
		if z >= 0 and z <= self:GetZoomLevels() - 1 then self:SetZoom(z) end
	end)
	local zone = Style.Text(holder, 12, "OUTLINE")
	zone:SetPoint("TOP", 0, -6)
	zone:Hide()
	Minimap:HookScript("OnEnter", function()
		zone:SetText(GetMinimapZoneText and GetMinimapZoneText() or GetZoneText())
		zone:Show()
	end)
	Minimap:HookScript("OnLeave", function() zone:Hide() end)
	MM:Refresh()
	ns.Movers.Register("minimap", holder, "TOPRIGHT,-8,-8", "Minimap")
end

function MM:Refresh()
	local s = ns.Scale.Snap(Settings.Get("minimap.size"))
	MM.holder:SetSize(s, s)
	if Minimap.SetSize then ns.SecureQueue.Run(function() Minimap:SetSize(s - 2, s - 2) end, "minimap:size") end
end
