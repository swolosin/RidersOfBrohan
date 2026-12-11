-- Party and raid frames on Blizzard's secure group headers (sorting, joining/leaving and
-- clicking all work in combat). Visuals reuse the unit frame elements (secret-safe).
-- party: 1-5 players (shown in a party, hidden in raids); raid: 6-40 players, 8 groups.
local _, ns = ...
local GF = ns:NewModule("GroupFrames", 21)
ns.GroupFrames = GF
local Settings, Style, Safe = ns.Settings, ns.Style, ns.Safe
local UF = ns.UnitFrames
local D = Settings.Define

D("unitframes.raid.enabled", { default = true, type = "boolean", basic = true, label = "Party & raid frames", module = "GroupFrames" })
D("unitframes.raid.width", { default = 72, type = "number", min = 40, max = 160, step = 2, basic = true, label = "Party/raid frame width", module = "GroupFrames" })
D("unitframes.raid.height", { default = 34, type = "number", min = 18, max = 80, step = 1, basic = true, label = "Party/raid frame height", module = "GroupFrames" })
D("unitframes.raid.spacing", { default = 3, type = "number", min = 0, max = 12, step = 1, label = "Gap between frames", module = "GroupFrames" })
D("unitframes.raid.growth", { default = "auto", type = "choice", choices = { "auto", "down", "right" }, label = "Party direction", desc = "auto = across for bottom-centre layouts, down otherwise", module = "GroupFrames" })
D("unitframes.raid.healthText", { default = "none", type = "choice", choices = { "none", "percent", "missing" }, basic = true, label = "Party/raid health text", module = "GroupFrames" })
D("unitframes.raid.sort", { default = "GROUP", type = "choice", choices = { "GROUP", "ROLE", "CLASS", "NAME" }, label = "Raid sort", module = "GroupFrames" })
D("unitframes.raid.showPlayer", { default = true, type = "boolean", label = "Show yourself in the party", module = "GroupFrames" })
D("unitframes.raid.debuffs", { default = false, type = "boolean", label = "Debuffs on group frames", desc = "Coming with the auras module", module = "GroupFrames" })
D("unitframes.raid.dispelHighlight", { default = false, type = "boolean", label = "Highlight debuffs you can dispel", desc = "Coming with the auras module", module = "GroupFrames" })
D("unitframes.raid.hotIndicators", { default = false, type = "boolean", label = "Your HoTs in frame corners", desc = "Coming with the auras module", module = "GroupFrames" })

GF.headers = {}
GF.buttons = {}   -- unit -> button (rebuilt when the header reassigns units)

local function Growth()
	local g = Settings.Get("unitframes.raid.growth")
	if g ~= "auto" then return g end
	local pos = ns.Movers.Position("party") or ""
	return pos:find("^BOTTOM") and "right" or "down"
end

local function StyleButton(b)
	if b.Health then return end
	Style.Panel(b, { alpha = 1 })
	b.Health = CreateFrame("StatusBar", nil, b)
	b.Health:SetStatusBarTexture(Style.bar)
	local m = ns.Scale.Snap(1)
	b.Health:SetPoint("TOPLEFT", m, -m)
	b.Health:SetPoint("BOTTOMRIGHT", -m, m)
	local bg = b.Health:CreateTexture(nil, "BACKGROUND")
	bg:SetAllPoints()
	bg:SetTexture(Style.blank)
	bg:SetVertexColor(0.06, 0.06, 0.07, 1)
	local over = CreateFrame("Frame", nil, b)
	over:SetAllPoints(b.Health)
	over:SetFrameLevel(b.Health:GetFrameLevel() + 2)
	b.Name = Style.Text(over, 11, "OUTLINE")
	b.Name:SetPoint("TOPLEFT", 3, -3)
	b.Name:SetPoint("TOPRIGHT", -3, -3)
	b.Name:SetJustifyH("LEFT")
	b.Name:SetWordWrap(false)
	b.HealthText = Style.Text(over, 10, "OUTLINE")
	b.HealthText:SetPoint("BOTTOMRIGHT", -3, 3)
	b.Role = over:CreateTexture(nil, "OVERLAY")
	b.Role:SetSize(12, 12)
	b.Role:SetPoint("BOTTOMLEFT", 2, 2)
	b.healthTextKey = "unitframes.raid.healthText"
	Style.HoverAccent(b)
end

local function RoleIcon(b)
	local role = UnitGroupRolesAssigned and UnitGroupRolesAssigned(b.unit)
	if Safe.CanUse(role) and role and role ~= "NONE" and b.Role.SetAtlas then
		b.Role:SetAtlas(role == "TANK" and "roleicon-tiny-tank" or role == "HEALER" and "roleicon-tiny-healer" or "roleicon-tiny-dps")
		b.Role:Show()
	else
		b.Role:Hide()
	end
end

function GF.Update(b)
	if not b.unit or not UnitExists(b.unit) then return end
	UF.UpdateHealth(b)
	UF.UpdateHealthColor(b)
	UF.UpdateName(b)
	UF.UpdateRange(b)
	RoleIcon(b)
end

local function Remap()
	local map = {}
	for _, h in pairs(GF.headers) do
		for i = 1, 40 do
			local b = h:GetAttribute("child" .. i)
			if not b then break end
			local u = b:GetAttribute("unit")
			if u and b:IsShown() then map[u] = b b.unit = u end
		end
	end
	GF.buttons = map
end

-- called (insecurely) by the header for every new button
local function InitButton(header, name)
	local b = _G[name]
	if not b then return end
	StyleButton(b)
	b:RegisterForClicks("AnyUp")
	b:HookScript("OnAttributeChanged", function(self, key, value)
		if key == "unit" then
			self.unit = value
			if value then GF.Update(self) end
			GF.dirty = true
		end
	end)
	b:HookScript("OnShow", function(self) GF.dirty = true if self.unit then GF.Update(self) end end)
end

local INIT = [[
	local header = self:GetParent()
	self:SetWidth(header:GetAttribute("cg-width"))
	self:SetHeight(header:GetAttribute("cg-height"))
	self:SetAttribute("*type1", "target")
	self:SetAttribute("*type2", "togglemenu")
	header:CallMethod("InitButton", self:GetName())
]]

local function Configure(h, kind)
	local w = ns.Scale.Snap(Settings.Get("unitframes.raid.width"))
	local hgt = ns.Scale.Snap(Settings.Get("unitframes.raid.height"))
	local gap = ns.Scale.Snap(Settings.Get("unitframes.raid.spacing"))
	h:SetAttribute("_ignore", true)
	h:SetAttribute("cg-width", w)
	h:SetAttribute("cg-height", hgt)
	if kind == "party" then
		local across = Growth() == "right"
		h:SetAttribute("showPlayer", Settings.Get("unitframes.raid.showPlayer"))
		h:SetAttribute("point", across and "LEFT" or "TOP")
		h:SetAttribute("xOffset", across and gap or 0)
		h:SetAttribute("yOffset", across and 0 or -gap)
	else
		local sort = Settings.Get("unitframes.raid.sort")
		h:SetAttribute("groupFilter", "1,2,3,4,5,6,7,8")
		if sort == "GROUP" then
			h:SetAttribute("groupBy", "GROUP") h:SetAttribute("groupingOrder", "1,2,3,4,5,6,7,8") h:SetAttribute("sortMethod", "INDEX")
		elseif sort == "ROLE" then
			h:SetAttribute("groupBy", "ASSIGNEDROLE") h:SetAttribute("groupingOrder", "TANK,HEALER,DAMAGER,NONE") h:SetAttribute("sortMethod", "NAME")
		elseif sort == "CLASS" then
			h:SetAttribute("groupBy", "CLASS") h:SetAttribute("groupingOrder", table.concat(ns.Forever.classes, ",")) h:SetAttribute("sortMethod", "NAME")
		else
			h:SetAttribute("groupBy", nil) h:SetAttribute("sortMethod", "NAME")
		end
		h:SetAttribute("point", "TOP")
		h:SetAttribute("yOffset", -gap)
		h:SetAttribute("maxColumns", 8)
		h:SetAttribute("unitsPerColumn", 5)
		h:SetAttribute("columnSpacing", gap)
		h:SetAttribute("columnAnchorPoint", "LEFT")
	end
	h:SetAttribute("_ignore", nil)
	-- resize existing buttons
	for i = 1, 40 do
		local b = h:GetAttribute("child" .. i)
		if not b then break end
		b:SetSize(w, hgt)
	end
	h:SetSize(kind == "party" and (Growth() == "right" and (w + gap) * 5 or w) or (w + gap) * 8, kind == "party" and (Growth() == "right" and hgt or (hgt + gap) * 5) or (hgt + gap) * 5)
end

local function Spawn(kind)
	local h = CreateFrame("Frame", "CGUI_" .. kind, UIParent, "SecureGroupHeaderTemplate")
	h.InitButton = InitButton
	h:SetAttribute("template", "SecureUnitButtonTemplate")
	h:SetAttribute("initialConfigFunction", INIT)
	if kind == "party" then
		h:SetAttribute("showParty", true)
		h:SetAttribute("showRaid", false)
		RegisterStateDriver(h, "visibility", "[@raid6,exists] hide; [group:party] show; hide")
	else
		h:SetAttribute("showRaid", true)
		RegisterStateDriver(h, "visibility", "[@raid6,exists] show; hide")
	end
	Configure(h, kind)
	GF.headers[kind] = h
	ns.Movers.Register(kind, h, kind == "party" and "LEFT,20,60" or "LEFT,20,0", kind == "party" and "Party" or "Raid")
	return h
end

local function HideBlizzard()
	for _, n in ipairs({ "PartyFrame", "CompactPartyFrame", "CompactRaidFrameContainer", "CompactRaidFrameManager" }) do
		local f = _G[n]
		if f then
			f:UnregisterAllEvents()
			f:SetParent(ns.hiddenParent or (function() local x = CreateFrame("Frame") x:Hide() ns.hiddenParent = x return x end)())
		end
	end
end

function GF:Enabled() return Settings.Get("unitframes.raid.enabled") end

function GF:Init()
	Spawn("party")
	Spawn("raid")
	ns.SecureQueue.Run(HideBlizzard, "gf:hideblizzard")
	local function ForUnit(_, unit, fn)
		if GF.dirty then Remap() GF.dirty = false end
		local b = unit and GF.buttons[unit]
		if b then fn(b) end
	end
	local map = {
		UNIT_HEALTH = UF.UpdateHealth, UNIT_MAXHEALTH = UF.UpdateHealth, UNIT_CONNECTION = UF.UpdateHealth,
		UNIT_NAME_UPDATE = UF.UpdateName, UNIT_FACTION = UF.UpdateHealthColor, UNIT_IN_RANGE_UPDATE = UF.UpdateRange,
	}
	for ev, fn in pairs(map) do ns:On(ev, function(e, unit) ForUnit(e, unit, fn) end) end
	ns:On("GROUP_ROSTER_UPDATE", function() GF.dirty = true end)
	ns:On("PLAYER_ROLES_ASSIGNED", function() Remap() for _, b in pairs(GF.buttons) do RoleIcon(b) end end)
	-- range for group members without events of their own (older clients): light poll.
	-- Own frame: the party header is hidden while in a raid, and hidden frames get no OnUpdate.
	local t = 0
	GF.poller = GF.poller or CreateFrame("Frame")
	GF.poller:SetScript("OnUpdate", function(_, el)
		t = t + el
		if t < 0.5 then return end
		t = 0
		if GF.dirty then Remap() GF.dirty = false end
		for _, b in pairs(GF.buttons) do UF.UpdateRange(b) end
	end)
end

function GF:Refresh()
	for kind, h in pairs(GF.headers) do
		ns.SecureQueue.Run(function() Configure(h, kind) end, "gf:configure:" .. kind)
	end
	Remap()
	for _, b in pairs(GF.buttons) do GF.Update(b) end
end
