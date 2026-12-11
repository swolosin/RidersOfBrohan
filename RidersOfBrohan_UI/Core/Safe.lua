-- Secret-value helpers. The one rule: feed secrets to widgets, never to Lua logic.
-- In restricted states (combat, encounters, instances, PvP) Forever returns secret values for
-- health, power, auras, casts, cooldowns... Tainted code may store/pass them, but no maths,
-- comparisons, # or table keys.
local _, ns = ...
local S = {}
ns.Safe = S

function S.IsSecret(v)
	return issecretvalue ~= nil and issecretvalue(v) or false
end

-- true when Lua may compare / do maths with v
function S.CanUse(v)
	if canaccessvalue then return canaccessvalue(v) end
	return not S.IsSecret(v)
end

-- returns v when usable, otherwise fallback
function S.Value(v, fallback)
	if S.CanUse(v) then return v end
	return fallback
end

local R = Enum and Enum.AddOnRestrictionType
function S.Restricted(kind)
	if not (C_RestrictedActions and C_RestrictedActions.GetAddOnRestrictionState and R) then
		return InCombatLockdown and InCombatLockdown() or false
	end
	local ok, state = pcall(C_RestrictedActions.GetAddOnRestrictionState, R[kind or "Combat"])
	return ok and state and state ~= 0 or false
end

-- Colour curve: points = { {0, r,g,b}, {0.5, r,g,b}, {1, r,g,b} }
function S.ColorCurve(points, step)
	if not (C_CurveUtil and C_CurveUtil.CreateColorCurve) then return nil end
	local c = C_CurveUtil.CreateColorCurve()
	if step and c.SetType and Enum.LuaCurveType then c:SetType(Enum.LuaCurveType.Step) end
	for _, p in ipairs(points) do c:AddPoint(p[1], CreateColor(p[2], p[3], p[4], p[5] or 1)) end
	return c
end

function S.Curve(points, step)
	if not (C_CurveUtil and C_CurveUtil.CreateCurve) then return nil end
	local c = C_CurveUtil.CreateCurve()
	if step and c.SetType and Enum.LuaCurveType then c:SetType(Enum.LuaCurveType.Step) end
	for _, p in ipairs(points) do c:AddPoint(p[1], p[2]) end
	return c
end

S.healthCurve = nil -- built lazily (CreateColor exists only in game)
function S.HealthColorCurve()
	S.healthCurve = S.healthCurve or S.ColorCurve({ { 0, 0.85, 0.2, 0.2 }, { 0.5, 0.95, 0.8, 0.2 }, { 1, 0.3, 0.85, 0.35 } })
	return S.healthCurve
end

-- Percent of a unit's health as a number for %d. Always a number (possibly secret): never test it.
function S.HealthPercent(unit)
	if UnitHealthPercent and CurveConstants then
		return UnitHealthPercent(unit, true, CurveConstants.ScaleTo100)
	end
	local cur, max = UnitHealth(unit), UnitHealthMax(unit)
	if S.CanUse(cur) and S.CanUse(max) and max > 0 then return math.floor(cur / max * 100 + 0.5) end
	return 0
end

function S.PowerPercent(unit, ptype)
	if UnitPowerPercent and CurveConstants then
		return UnitPowerPercent(unit, ptype, true, CurveConstants.ScaleTo100)
	end
	local cur, max = UnitPower(unit, ptype), UnitPowerMax(unit, ptype)
	if S.CanUse(cur) and S.CanUse(max) and max > 0 then return math.floor(cur / max * 100 + 0.5) end
	return 0
end

local abbrev
function S.Short(v)
	if AbbreviateNumbers then
		if not abbrev and CreateAbbreviateConfig then
			abbrev = CreateAbbreviateConfig({ { breakpoint = 1e9, abbreviation = "B", significandDivisor = 1e7, fractionDivisor = 100 },
				{ breakpoint = 1e6, abbreviation = "M", significandDivisor = 1e4, fractionDivisor = 100 },
				{ breakpoint = 1e4, abbreviation = "K", significandDivisor = 100, fractionDivisor = 10 } })
		end
		return AbbreviateNumbers(v, abbrev)
	end
	if not S.CanUse(v) then return v end
	if v >= 1e6 then return ("%.1fM"):format(v / 1e6) elseif v >= 1e4 then return ("%.0fK"):format(v / 1e3) end
	return tostring(v)
end

-- Text that is empty when zero (secret-safe)
function S.HideZero(v)
	if C_StringUtil and C_StringUtil.TruncateWhenZero then return C_StringUtil.TruncateWhenZero(v) end
	if S.CanUse(v) and v == 0 then return "" end
	return v
end

function S.Wrap(text, prefix, suffix)
	if C_StringUtil and C_StringUtil.WrapString then return C_StringUtil.WrapString(text, prefix or "", suffix or "") end
	return (prefix or "") .. tostring(text) .. (suffix or "")
end

function S.ClassColor(token)
	if C_ClassColor and C_ClassColor.GetClassColor then return C_ClassColor.GetClassColor(token) end
	local c = RAID_CLASS_COLORS and RAID_CLASS_COLORS[token]
	return c
end
