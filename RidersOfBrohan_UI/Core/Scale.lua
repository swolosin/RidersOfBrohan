-- Pixel-perfect scaling. One physical pixel = mult UI units; every size/offset goes through Snap.
local _, ns = ...
local Sc = ns:NewModule("Scale", 1)
ns.Scale = Sc

Sc.mult = 1
Sc.perfect = 1

function Sc.ScreenHeight()
	local _, h
	if GetPhysicalScreenSize then _, h = GetPhysicalScreenSize() end
	return (h and h > 0) and h or 1080
end

function Sc.Compute()
	local h = Sc.ScreenHeight()
	Sc.perfect = 768 / h
	local want = ns.Settings.Get("general.scale")
	if not want or want <= 0 then
		want = math.max(0.4, math.min(1.15, Sc.perfect))
		-- very small perfect scales are unreadable on 4K: prefer 2 physical pixels per UI pixel
		if want < 0.5 then want = want * 2 end
	end
	Sc.scale = want
	Sc.mult = Sc.perfect / want
	return want
end

function Sc.Snap(x)
	local m = Sc.mult
	if not x or m == 0 then return x end
	return m * math.floor(x / m + 0.5)
end

function Sc:Init()
	self:Refresh()
end

function Sc:Refresh()
	local s = Sc.Compute()
	ns.SecureQueue.Run(function()
		if UIParent and UIParent.SetScale and UIParent.GetScale and math.abs((UIParent:GetScale() or 1) - s) > 0.001 then
			UIParent:SetScale(s)
		end
	end, "uiscale")
	ns:Fire("ROBUI_SCALE_CHANGED", s)
end

ns:On("UI_SCALE_CHANGED", function() if ns.ready then Sc:Refresh() end end)
ns:On("DISPLAY_SIZE_CHANGED", function() if ns.ready then Sc:Refresh() end end)
