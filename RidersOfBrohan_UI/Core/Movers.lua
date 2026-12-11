-- Movers: every positioned element registers here. /robui move shows drag handles; positions are
-- saved edge-relative ("POINT,x,y" against the screen) so they survive resolution changes.
-- Precedence: profile mover (player/AI moved it) > preset mover > the element's default.
local _, ns = ...
local M = ns:NewModule("Movers", 3)
ns.Movers = M

M.items = {}   -- key -> { frame, default, label, handle }
M.unlocked = false
M.grid = 8

local function Parse(s)
	if type(s) ~= "string" then return nil end
	local p, x, y = s:match("^(%u+),(-?[%d%.]+),(-?[%d%.]+)$")
	if not p then return nil end
	return p, tonumber(x), tonumber(y)
end
M.Parse = Parse

function M.Position(key)
	local item = M.items[key]
	local prof = ns.Settings.profile
	return (prof and prof.movers[key]) or ns.Presets.Mover(prof and prof.preset, key) or (item and item.default)
end

function M.Apply(key)
	local item = M.items[key]
	if not item then return end
	local p, x, y = Parse(M.Position(key))
	if not p then return end
	ns.SecureQueue.Run(function()
		item.frame:ClearAllPoints()
		item.frame:SetPoint(p, UIParent, p, ns.Scale.Snap(x), ns.Scale.Snap(y))
	end, "mover:" .. key)
end

-- frame: the element (secure frames are fine: positioning is queued out of combat)
function M.Register(key, frame, default, label)
	M.items[key] = { frame = frame, default = default, label = label or key }
	M.Apply(key)
end

-- Pick the anchor by screen region so the offset is from the nearest edge.
function M.Anchor(cx, cy, w, h)
	local v = (cy > h * 2 / 3) and "TOP" or (cy < h / 3) and "BOTTOM" or ""
	local hz = (cx > w * 2 / 3) and "RIGHT" or (cx < w / 3) and "LEFT" or ""
	local p = v .. hz
	if p == "" then p = "CENTER" end
	local x = (hz == "LEFT") and cx or (hz == "RIGHT") and (cx - w) or (cx - w / 2)
	local y = (v == "TOP") and (cy - h) or (v == "BOTTOM") and cy or (cy - h / 2)
	return p, math.floor(x + 0.5), math.floor(y + 0.5)
end

function M.Save(key, frame)
	local w, h = UIParent:GetWidth(), UIParent:GetHeight()
	local p, x, y
	local fp = frame:GetPoint()
	local left, bottom, fw, fh = frame:GetRect()
	if not left then return end
	local cx, cy = left + fw / 2, bottom + fh / 2
	p = M.Anchor(cx, cy, w, h)
	-- offset of the frame's same-named point from the same screen point
	local ex = (p:find("LEFT") and left) or (p:find("RIGHT") and (left + fw - w)) or (cx - w / 2)
	local ey = (p:find("TOP") and (bottom + fh - h)) or (p:find("BOTTOM") and bottom) or (cy - h / 2)
	x, y = math.floor(ex + 0.5), math.floor(ey + 0.5)
	if M.grid and IsShiftKeyDown and not IsShiftKeyDown() then
		x = M.grid * math.floor(x / M.grid + 0.5)
		y = M.grid * math.floor(y / M.grid + 0.5)
	end
	ns.Settings.profile.movers[key] = ("%s,%d,%d"):format(p, x, y)
	M.Apply(key)
	return fp
end

function M.Reset(key)
	local movers = ns.Settings.profile.movers
	if key then movers[key] = nil M.Apply(key) return end
	for k in pairs(movers) do movers[k] = nil end
	for k in pairs(M.items) do M.Apply(k) end
end

local function Handle(key, item)
	if item.handle then return item.handle end
	local h = CreateFrame("Button", nil, UIParent)
	h:SetFrameStrata("DIALOG")
	h:SetAllPoints(item.frame)
	ns.Style.Panel(h, { alpha = 0.55 })
	ns.Style.SetBorderColor(h, ns.Style.Accent())
	local t = ns.Style.Text(h, 11)
	t:SetPoint("CENTER")
	t:SetText(item.label)
	h:SetMovable(true)
	h:EnableMouse(true)
	h:RegisterForDrag("LeftButton")
	h:RegisterForClicks("RightButtonUp")
	h:SetScript("OnDragStart", function()
		if InCombatLockdown() then return end
		item.frame:SetMovable(true)
		item.frame:StartMoving()
	end)
	h:SetScript("OnDragStop", function()
		item.frame:StopMovingOrSizing()
		M.Save(key, item.frame)
	end)
	h:SetScript("OnClick", function() M.Reset(key) end) -- right-click: back to preset
	item.handle = h
	return h
end

function M.Unlock(on)
	if InCombatLockdown and InCombatLockdown() then ns.Print("Can't move frames in combat.") return end
	M.unlocked = on
	for key, item in pairs(M.items) do
		local h = Handle(key, item)
		if on then h:Show() else h:Hide() end
	end
	ns.Print(on and "Drag frames to move them (Shift = no grid, right-click = reset). /robui move again to lock." or "Frames locked.")
end

function M:Refresh() for k in pairs(M.items) do M.Apply(k) end end
ns:On("PLAYER_REGEN_DISABLED", function() if M.unlocked then M.Unlock(false) end end)
