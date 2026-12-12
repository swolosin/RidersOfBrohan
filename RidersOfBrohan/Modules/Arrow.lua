-- RidersOfBrohan: the guidance arrow.
-- Sits above your character (screen centre, raised), rotates toward the current
-- goal relative to the way you're facing, and shows goal + distance.
--   Left-click  : repeat the current instruction in chat
--   Right-click : skip this goal for 5 minutes
--   Shift-drag  : move (when unlocked)
local _, ns = ...

local Arrow = {}
ns.Arrow = Arrow

local TEX = "Interface\\AddOns\\RidersOfBrohan\\Media\\arrow"
local f, tex, title, sub
local target -- { mapID, x, y, title, note, radius }
local blizzPinSet = false
local shownYd, shownDir -- what the distance line shows now (Arrow.Update)

local function SavePosition()
	local point, _, _, x, y = f:GetPoint()
	ns.db.arrow.point, ns.db.arrow.x, ns.db.arrow.y = point, x, y
end

local function Build()
	f = CreateFrame("Button", "RidersOfBrohanArrow", UIParent)
	f:SetSize(220, 110)
	f:SetFrameStrata("MEDIUM")
	f:SetClampedToScreen(true)
	f:SetMovable(true)
	f:RegisterForDrag("LeftButton")
	f:RegisterForClicks("LeftButtonUp", "RightButtonUp")

	tex = f:CreateTexture(nil, "ARTWORK")
	Arrow.textureOK = tex:SetTexture(TEX) -- modern clients return false if the file is missing
	if Arrow.textureOK == false then
		-- fall back to a built-in texture so there's always something to rotate
		tex:SetTexture("Interface\\Minimap\\MinimapArrow")
	end
	tex:SetSize(56, 56)
	tex:SetPoint("TOP", f, "TOP", 0, 0)

	title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
	title:SetPoint("TOP", tex, "BOTTOM", 0, -2)
	title:SetWidth(320)
	title:SetWordWrap(true)

	sub = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
	sub:SetPoint("TOP", title, "BOTTOM", 0, -2)
	sub:SetWidth(320)

	f:SetScript("OnDragStart", function(self)
		if not ns.db.arrow.locked and IsShiftKeyDown() then self:StartMoving() end
	end)
	f:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() SavePosition() end)
	f:SetScript("OnClick", function(_, button)
		if button == "RightButton" then ns.Guide:Skip() else ns.Guide:Announce(true) end
	end)
	f:SetScript("OnEnter", function(self)
		GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
		GameTooltip:AddLine("Riders of Brohan")
		if target then
			GameTooltip:AddLine(target.title or "", 1, 1, 1, true)
			if target.note then GameTooltip:AddLine(target.note, 0.8, 0.8, 0.8, true) end
			if target.mapID and target.x then
				GameTooltip:AddLine(("%s  %.1f, %.1f"):format(ns.Map.Name(target.mapID) or "?", target.x * 100, target.y * 100), 0.6, 0.8, 1)
			end
		end
		GameTooltip:AddLine("Left-click: repeat   Right-click: skip   Shift-drag: move", 0.5, 0.5, 0.5)
		GameTooltip:Show()
	end)
	f:SetScript("OnLeave", function() GameTooltip:Hide() end)

	local elapsed = 0
	f:SetScript("OnUpdate", function(_, e)
		elapsed = elapsed + e
		if elapsed < 0.03 then return end
		elapsed = 0
		ns.Safe("arrow", Arrow.Update)
	end)
end

function Arrow.ApplySettings()
	if not f then Build() end
	local a = ns.db.arrow
	f:ClearAllPoints()
	f:SetPoint(a.point or "CENTER", UIParent, a.point or "CENTER", a.x or 0, a.y or 280)
	f:SetScale(a.scale or 1)
	f:SetShown(a.shown and ns.Active() and target ~= nil)
end

local function ClearBlizzardPin()
	if blizzPinSet and C_Map.ClearUserWaypoint then pcall(C_Map.ClearUserWaypoint) end
	blizzPinSet = false
end

local function SetBlizzardPin(t)
	ClearBlizzardPin()
	if not (ns.db.blizzWaypoint and t.mapID and t.x and UiMapPoint and C_Map.SetUserWaypoint) then return end
	if C_Map.CanSetUserWaypointOnMap and not C_Map.CanSetUserWaypointOnMap(t.mapID) then return end
	local ok = pcall(C_Map.SetUserWaypoint, UiMapPoint.CreateFromCoordinates(t.mapID, t.x, t.y))
	if ok then blizzPinSet = true end -- no C_SuperTrack call: reported protected on Forever
end

function Arrow.SetTarget(t)
	if not f then Build() end
	local same = target and t and target.mapID == t.mapID and target.x == t.x and target.y == t.y
	target = t
	if not t then
		ClearBlizzardPin()
		f:Hide()
		return
	end
	if not same then SetBlizzardPin(t) end
	title:SetText(t.title or "")
	f:SetShown(ns.db.arrow.shown and ns.Active())
	Arrow.Update()
end

function Arrow.GetTarget() return target end

function Arrow.CanRotate()
	if not f then Build() end
	return type(tex.SetRotation) == "function"
end

function Arrow.Update()
	if not (target and f:IsShown()) then return end
	if not (target.mapID and target.x) then
		tex:Hide()
		sub:SetText(target.note or "")
		shownYd = nil
		return
	end
	local dist, bearing = ns.Map.FromPlayer(target.mapID, target.x, target.y)
	if not dist then
		tex:Hide()
		shownYd = nil
		if bearing == "continent" then
			sub:SetText("|cffffd100Other continent:|r take a boat / zeppelin / flight to " .. (ns.Map.Name(target.mapID) or "?"))
		else
			sub:SetText("|cff999999(no position here - head outside)|r")
		end
		return
	end
	tex:Show()
	local facing = GetPlayerFacing and GetPlayerFacing()
	if facing then
		local rel = ns.Map.Relative(bearing, facing)
		tex:SetRotation(rel)
		-- green when you're facing it, through yellow, to red when it's behind you
		local a = math.abs(rel) / math.pi
		tex:SetVertexColor(math.min(1, a * 2), math.min(1, 2 - a * 2), 0.15)
	end
	-- the distance line: a new string only when the shown yard or compass point changes (not 33 a second)
	local yd, dir = math.floor(dist), ns.Map.Compass(bearing)
	if yd ~= shownYd or dir ~= shownDir then
		shownYd, shownDir = yd, dir
		sub:SetText(("%s  |cffaaaaaa%s|r"):format(ns.Map.FormatDistance(dist), dir))
	end
	if dist <= (target.radius or ns.db.arriveYards or 12) then
		ns.Guide:Arrived(target)
	end
end

ns:On("CG_READY", function() Arrow.ApplySettings() end)
