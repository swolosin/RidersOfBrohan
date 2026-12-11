-- Tooltips: flat panel in our style, class-coloured player names, item borders by quality,
-- "Target: <name>" line, optional anchor at the cursor. Every read of tooltip/unit data is
-- guarded: in restricted states names and lines can be secret.
local _, ns = ...
local TT = ns:NewModule("Tooltip", 32)
ns.Tooltip = TT
local Settings, Style, Safe = ns.Settings, ns.Style, ns.Safe
local D = Settings.Define

D("tooltip.enabled", { default = true, type = "boolean", basic = true, label = "Styled tooltips", module = "Tooltip" })
D("tooltip.cursor", { default = false, type = "boolean", basic = true, label = "Tooltip at the mouse", module = "Tooltip" })
D("tooltip.hideInCombat", { default = false, type = "boolean", label = "Hide unit tooltips in combat", module = "Tooltip" })

local TIPS = { "GameTooltip", "ItemRefTooltip", "ShoppingTooltip1", "ShoppingTooltip2", "EmbeddedItemTooltip" }

local function Skin(tt)
	if not tt or tt.cguiSkinned then return end
	tt.cguiSkinned = true
	if tt.NineSlice then tt.NineSlice:SetAlpha(0) end
	if tt.SetBackdrop then pcall(tt.SetBackdrop, tt, nil) end
	Style.Panel(tt, { alpha = 0.92 })
	-- the panel textures sit on the tooltip itself; keep them under the text
	if tt.cguiBg then tt.cguiBg:SetDrawLayer("BACKGROUND", -8) end
end

local function Border(tt, r, g, b) if tt.cguiEdges then Style.SetBorderColor(tt, { r, g, b }) end end

-- Pure part (tested): colour for a unit's name, or nil
function TT.NameColor(unit)
	if not UnitIsPlayer(unit) then return nil end
	local _, class = UnitClass(unit)
	if not Safe.CanUse(class) or not class then return nil end
	local c = RAID_CLASS_COLORS and RAID_CLASS_COLORS[class]
	return c and { c.r, c.g, c.b } or nil
end

local function OnUnit(tt)
	if tt ~= GameTooltip or not Settings.Get("tooltip.enabled") then return end
	local _, unit = tt:GetUnit()
	if not unit or not Safe.CanUse(unit) then return end
	if Settings.Get("tooltip.hideInCombat") and InCombatLockdown() then tt:Hide() return end
	local c = TT.NameColor(unit)
	local line = _G.GameTooltipTextLeft1
	if c and line then line:SetTextColor(c[1], c[2], c[3]) Border(tt, c[1], c[2], c[3]) else Border(tt, 0, 0, 0) end
	local target = unit .. "target"
	if UnitExists(target) then
		local name = UnitName(target)
		if Safe.CanUse(name) and name then
			local tc = TT.NameColor(target) or { 1, 1, 1 }
			local isMe = UnitIsUnit(target, "player")
			if not Safe.CanUse(isMe) then isMe = false end
			tt:AddLine(("Target: |cff%02x%02x%02x%s|r"):format(tc[1] * 255, tc[2] * 255, tc[3] * 255, isMe and ">> YOU <<" or name))
		end
	end
end

local function OnItem(tt)
	if not Settings.Get("tooltip.enabled") or not tt.GetItem then return end
	local _, link = tt:GetItem()
	if not link or not Safe.CanUse(link) then return end
	local q = C_Item and C_Item.GetItemQualityByID and C_Item.GetItemQualityByID(link)
	local c = q and ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[q]
	if c and q > 1 then Border(tt, c.r, c.g, c.b) else Border(tt, 0, 0, 0) end
end

function TT:Enabled() return Settings.Get("tooltip.enabled") end

function TT:Init()
	for _, n in ipairs(TIPS) do Skin(_G[n]) end
	if TooltipDataProcessor and Enum and Enum.TooltipDataType then
		TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Unit, function(tt) pcall(OnUnit, tt) end)
		TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, function(tt) pcall(OnItem, tt) end)
	end
	if GameTooltip_SetDefaultAnchor then
		hooksecurefunc("GameTooltip_SetDefaultAnchor", function(tt, parent)
			if tt:IsForbidden() or not Settings.Get("tooltip.cursor") then return end
			tt:SetOwner(parent, "ANCHOR_CURSOR_RIGHT", 20, 20)
		end)
	end
	if GameTooltip then GameTooltip:HookScript("OnTooltipCleared", function(tt) Border(tt, 0, 0, 0) end) end
end

function TT:Refresh() end
