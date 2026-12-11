-- The AI sets the UI up. It writes a proposal into Data\UIPlan.lua (ns.UIPlan) through the
-- MCP tool set_ui; after /reload the player sees it with /cgui setup and applies it with
-- /cgui setup yes. Nothing changes until the player says yes.
--
-- ns.UIPlan = { id = "...", why = "one line", preset = "HEALER", changes = { [path] = value },
--               movers = { key = "POINT,x,y" }, notes = { "why this change", ... } }
local _, ns = ...
local A = ns:NewModule("AIBridge", 5)
ns.AIBridge = A

function A.Plan()
	local p = ns.UIPlan
	if type(p) ~= "table" or not (p.preset or p.changes or p.movers) then return nil end
	return p
end

local function Fmt(v)
	if type(v) == "table" then return ("{%s}"):format(table.concat(v, ",")) end
	return tostring(v)
end

-- Lines describing what would change (also used by tests and the settings window).
function A.Diff(plan)
	plan = plan or A.Plan()
	local out = {}
	if not plan then return out end
	local S = ns.Settings
	if plan.preset and plan.preset ~= (S.profile and S.profile.preset) then
		local p = ns.Presets.list[plan.preset]
		out[#out + 1] = ("Layout: %s -> %s"):format(S.profile.preset or "?", p and p.label or ("unknown " .. plan.preset))
	end
	local paths = {}
	for path in pairs(plan.changes or {}) do paths[#paths + 1] = path end
	table.sort(paths)
	for _, path in ipairs(paths) do
		local def = S.schema[path]
		local now = S.Get(path)
		local v = plan.changes[path]
		if not def then
			out[#out + 1] = ("(skipped unknown setting %s)"):format(path)
		elseif Fmt(now) ~= Fmt(v) then
			out[#out + 1] = ("%s: %s -> %s"):format(def.label or path, Fmt(now), Fmt(v))
		end
	end
	local keys = {}
	for key in pairs(plan.movers or {}) do keys[#keys + 1] = key end
	table.sort(keys)
	for _, key in ipairs(keys) do
		if ns.Movers.Position(key) ~= plan.movers[key] then
			out[#out + 1] = ("Move %s to %s"):format(key, plan.movers[key])
		end
	end
	return out
end

function A.Show()
	local plan = A.Plan()
	if not plan then ns.Print("No UI setup from your AI yet. Ask it to set up your UI, then /reload.") return end
	local lines = A.Diff(plan)
	if #lines == 0 then ns.Print("Your UI already matches the AI's setup.") return end
	ns.Print(("AI setup%s:"):format(plan.why and (" - " .. plan.why) or ""))
	for _, l in ipairs(lines) do ns.Print("  " .. l) end
	for _, n in ipairs(plan.notes or {}) do ns.Print("  |cff9d9d9d" .. n .. "|r") end
	ns.Print("Type |cff4fc3f7/cgui setup yes|r to apply (out of combat).")
end

function A.Apply()
	local plan = A.Plan()
	if not plan then return false, "no plan" end
	if InCombatLockdown and InCombatLockdown() then ns.Print("Wait until combat ends.") return false, "combat" end
	local S = ns.Settings
	if plan.preset then
		local ok, err = S.SetPreset(plan.preset)
		if not ok then ns.Print(err) end
	end
	local errors = S.SetMany(plan.changes or {})
	for key, pos in pairs(plan.movers or {}) do
		if ns.Movers.Parse(pos) then S.profile.movers[key] = pos else errors[#errors + 1] = "bad position for " .. key end
	end
	S.RefreshDirty()
	ns.Movers:Refresh()
	CGUI_DB.appliedPlan = plan.id
	for _, e in ipairs(errors) do ns.Print("|cffff6060" .. e .. "|r") end
	ns.Print("Applied. " .. (#errors > 0 and "Some changes were skipped (above)." or "Undo any time with /cgui reset."))
	return true, errors
end

function A:Init()
	-- what the AI sees next time (SavedVariables are written on reload/logout)
	ns:On("CGUI_READY", function() CGUI_DB.snapshot = A.Snapshot() end)
	ns:On("PLAYER_LOGOUT", function() CGUI_DB.snapshot = A.Snapshot() end)
	local plan = A.Plan()
	if plan and plan.id and CGUI_DB.appliedPlan ~= plan.id and #A.Diff(plan) > 0 then
		C_Timer.After(3, function() ns.Print("Your AI suggested a UI setup. |cff4fc3f7/cgui setup|r to see it.") end)
	end
end

-- What the AI sees in the snapshot (the quest guide copies this into its sync file).
function A.Snapshot()
	local sw, sh
	if GetPhysicalScreenSize then sw, sh = GetPhysicalScreenSize() end
	local s = ns.Settings.Export()
	s.screen = sw and { sw, sh } or nil
	s.scale = ns.Scale.scale
	s.modules = {}
	for _, m in ipairs(ns.order) do s.modules[m.name] = m.enabled end
	s.errors = {}
	for i = math.max(1, #ns.errors - 9), #ns.errors do s.errors[#s.errors + 1] = ns.errors[i].where .. ": " .. ns.errors[i].err:sub(1, 160) end
	local _, class = UnitClass("player")
	s.class, s.character = class, ns.Settings.charKey
	return s
end
