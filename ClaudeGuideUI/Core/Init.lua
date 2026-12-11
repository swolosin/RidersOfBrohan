-- ClaudeGuide UI: core. Modules register here and start in an explicit order, each in xpcall
-- so one broken module never stops the others. One shared event frame for everything.
local addonName, ns = ...
CGUI = ns -- global handle for the quest guide, the AI bridge and /dump debugging

ns.name = addonName
ns.version = "0.1.0"
ns.modules, ns.order = {}, {}
ns.errors = {}

local events = CreateFrame("Frame")
local handlers = {}

function ns:On(event, fn)
	if not handlers[event] then
		handlers[event] = {}
		if not event:find("^CGUI_") then
			local ok = pcall(events.RegisterEvent, events, event)
			if not ok then ns.Error("unknown event", event) end
		end
	end
	table.insert(handlers[event], fn)
end

local function Trace(e) return tostring(e) .. (debugstack and ("\n" .. debugstack(2)) or "") end

function ns:Fire(event, ...)
	for _, fn in ipairs(handlers[event] or {}) do
		local args = { ... }
		local n = select("#", ...)
		local ok, err = xpcall(function() return fn(event, unpack(args, 1, n)) end, Trace)
		if not ok then ns.Error(event, err) end
	end
end

events:SetScript("OnEvent", function(_, event, ...) ns:Fire(event, ...) end)

function ns.Print(msg)
	DEFAULT_CHAT_FRAME:AddMessage("|cff4fc3f7CG UI|r " .. tostring(msg))
end

function ns.Error(where, err)
	table.insert(ns.errors, { where = where, err = tostring(err), at = time and time() or 0 })
	if #ns.errors > 50 then table.remove(ns.errors, 1) end
end

-- order: lower starts first (core 0-9, modules 10+)
function ns:NewModule(name, order)
	local m = { name = name, order = order or 50, enabled = false }
	ns.modules[name] = m
	table.insert(ns.order, m)
	return m
end

-- Another full UI suite owns the same frames: stay in standby (core + settings only) so the two
-- never fight. Turn the other one off on the AddOns list to switch.
ns.RIVALS = { "ElvUI", "Tukui" }
function ns.Rival()
	local loaded = (C_AddOns and C_AddOns.IsAddOnLoaded) or IsAddOnLoaded
	for _, n in ipairs(ns.RIVALS) do
		if loaded and loaded(n) then return n end
	end
end

local function StartModules()
	table.sort(ns.order, function(a, b) return a.order < b.order end)
	ns.standby = ns.Rival()
	if ns.standby then
		print(("|cff33ccffClaudeGuideUI|r is on standby because %s is running. To try it, turn %s off on the AddOns list (character select) and reload."):format(ns.standby, ns.standby))
	end
	for _, m in ipairs(ns.order) do
		local want = ((not m.Enabled) or m:Enabled()) and not (ns.standby and m.order >= 10)
		if want and m.Init then
			local ok, err = xpcall(function() m:Init() end, tostring)
			m.enabled = ok
			if not ok then ns.Error("init " .. m.name, err) end
		end
	end
end

ns:On("ADDON_LOADED", function(_, name)
	if name ~= addonName then return end
	ns.Settings.Load()
	ns:Fire("CGUI_SETTINGS_READY")
end)

ns:On("PLAYER_LOGIN", function()
	StartModules()
	ns.ready = true
	ns:Fire("CGUI_READY")
end)
