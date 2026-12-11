-- Player buffs and debuffs on Blizzard's AuraContainer widget (the Forever/modern way: the
-- client picks, sorts and times the auras; we only style the buttons, so it all works while
-- aura data is secret in combat). Weapon imbues (poisons, oils, Rockbiter...) show first.
-- If the widget is missing, Blizzard's buff frame is left alone.
local _, ns = ...
local AU = ns:NewModule("Auras", 22)
ns.Auras = AU
local Settings, Style = ns.Settings, ns.Style
local D = Settings.Define

D("auras.enabled", { default = true, type = "boolean", basic = true, label = "Buffs & debuffs", desc = "Replace Blizzard's buff frame (reload)", module = "Auras" })
D("auras.size", { default = 32, type = "number", min = 20, max = 56, step = 1, basic = true, label = "Buff icon size", module = "Auras" })
D("auras.debuffSize", { default = 40, type = "number", min = 20, max = 64, step = 1, label = "Debuff icon size", module = "Auras" })
D("auras.perRow", { default = 12, type = "number", min = 4, max = 24, step = 1, label = "Icons per row", module = "Auras" })
D("auras.spacing", { default = 4, type = "number", min = 0, max = 12, step = 1, label = "Gap between icons", module = "Auras" })
D("auras.sort", { default = "Expiration", type = "choice", choices = { "Expiration", "Name", "Default" }, label = "Sort buffs by", module = "Auras" })

AU.containers = {}

local function Enumv(tbl, key) return tbl and tbl[key] end

local function InitButton(size)
	return function(button)
		if button.cgStyled then return end
		button.cgStyled = true
		Style.Panel(button, { alpha = 1 })
		button.Icon = button:CreateTexture(nil, "ARTWORK")
		local m = ns.Scale.Snap(1)
		button.Icon:SetPoint("TOPLEFT", m, -m)
		button.Icon:SetPoint("BOTTOMRIGHT", -m, m)
		Style.CropIcon(button.Icon)
		if button.SetIcon then button:SetIcon(button.Icon) end
		button.Cooldown = CreateFrame("Cooldown", nil, button, "CooldownFrameTemplate")
		button.Cooldown:SetAllPoints(button.Icon)
		button.Cooldown:SetReverse(true)
		button.Cooldown:SetDrawEdge(false)
		if button.SetDurationCooldown then button:SetDurationCooldown(button.Cooldown) end
		button.Count = Style.Text(button, 12, "OUTLINE")
		button.Count:SetPoint("BOTTOMRIGHT", -1, 2)
		if button.SetApplicationCount then button:SetApplicationCount(button.Count) end
		if button.SetCancelAuraButtons then
			button:SetCancelAuraButtons(GetCVarBool and GetCVarBool("ActionButtonUseKeyDown") and "RightButtonDown" or "RightButtonUp")
		end
		-- debuff border by dispel type (Magic blue, Curse purple, Disease brown, Poison green)
		if button.AddDispelTypeTexture and button.cguiEdges then
			for _, e in ipairs(button.cguiEdges) do pcall(button.AddDispelTypeTexture, button, e, {}) end
		end
		button:SetSize(size, size)
	end
end

local function Layout(_c, size)
	local gap = ns.Scale.Snap(Settings.Get("auras.spacing"))
	return { elementWidth = size, elementHeight = size, elementSpacing = gap, lineSpacing = gap, groupSpacing = gap * 3 }
end

local function Flow(c, size)
	local FD, FA = AnchorUtil and AnchorUtil.FlowDirection, AnchorUtil and AnchorUtil.FlowLayoutAxis
	if FD and FA then
		c:SetFlowLayoutAnchorPoint("TOPRIGHT")
		c:SetFlowLayoutGrowthDirection(FD.Left, FD.Down)
		c:SetFlowLayoutAxis(FA.Horizontal)
	end
	c:SetFlowLayoutPadding(0, 0, 0, 0)
	c:SetFlowLayoutMaximumLineSize((size + ns.Scale.Snap(Settings.Get("auras.spacing"))) * Settings.Get("auras.perRow"))
end

local function Make(key, filter, sizeKey, withEnchants)
	local ok, c = pcall(CreateFrame, "AuraContainer", "ROBUI_" .. key, UIParent, "CustomAuraContainerTemplate, DisableUntrustedLayoutScriptsTemplate")
	if not ok or not c or not c.AddAuraGroup then return nil end
	local size = ns.Scale.Snap(Settings.Get(sizeKey))
	c:SetUnit("player")
	c:AddAuraGroup(key, filter, {
		initializeFrame = InitButton(size),
		maxFrameCount = 40,
		sortMethod = Enumv(AuraContainerSortMethod, Settings.Get("auras.sort")) or Enumv(AuraContainerSortMethod, "Default"),
		sortDirection = Enumv(AuraContainerSortDirection, "Normal"),
		layout = Layout(c, size),
	})
	local slot = AuraContainerItemEnchantmentSlot
	if withEnchants and slot and c.AddItemEnchantment then
		local grp = { initializeFrame = InitButton(size) }
		c:AddItemEnchantment(slot.MainHand, grp)
		c:AddItemEnchantment(slot.OffHand, grp)
		if c.SetItemEnchantmentLayout and CustomAuraContainerItemEnchantmentPlacement then
			c:SetItemEnchantmentLayout({ elementSpacing = ns.Scale.Snap(Settings.Get("auras.spacing")), placement = CustomAuraContainerItemEnchantmentPlacement.BeforeAuraGroups })
		end
	end
	Flow(c, size)
	c:SetSize((size + 4) * Settings.Get("auras.perRow"), size * 2)
	c.cgKey, c.cgSizeKey = key, sizeKey
	if c.SetEnabled then c:SetEnabled(true) end
	c:Show()
	return c
end

function AU:Enabled() return Settings.Get("auras.enabled") end

function AU:Init()
	local buffs = Make("buffs", "HELPFUL", "auras.size", true)
	if not buffs then
		ns.Error("auras", "AuraContainer widget not available; keeping Blizzard's buff frame")
		return
	end
	local debuffs = Make("debuffs", "HARMFUL", "auras.debuffSize", false)
	AU.containers.buffs, AU.containers.debuffs = buffs, debuffs
	ns.Movers.Register("buffs", buffs, "TOPRIGHT,-220,-10", "Buffs")
	if debuffs then ns.Movers.Register("debuffs", debuffs, "TOPRIGHT,-220,-120", "Debuffs") end
	ns.SecureQueue.Run(function()
		for _, n in ipairs({ "BuffFrame", "DebuffFrame" }) do
			local f = _G[n]
			if f then f:UnregisterAllEvents() f:SetParent(ns.hiddenParent or (function() local x = CreateFrame("Frame") x:Hide() ns.hiddenParent = x return x end)()) end
		end
	end, "auras:hideblizzard")
end

function AU:Refresh()
	-- never reconfigure while restricted (Blizzard ignores or errors); retried after combat
	if ns.Safe.Restricted("Combat") then
		ns.SecureQueue.Run(function() AU:Refresh() end, "auras:refresh")
		return
	end
	for key, c in pairs(AU.containers) do
		local size = ns.Scale.Snap(Settings.Get(c.cgSizeKey))
		if c.SetAuraGroupLayout then c:SetAuraGroupLayout(key, Layout(c, size)) end
		if c.SetAuraGroupSortMethod and key == "buffs" then
			c:SetAuraGroupSortMethod(key, Enumv(AuraContainerSortMethod, Settings.Get("auras.sort")), Enumv(AuraContainerSortDirection, "Normal"))
		end
		Flow(c, size)
		if c.UpdateAllAuras then c:UpdateAllAuras() end
	end
end
