-- Settings: one schema drives everything (settings window, validation, the AI's set_ui tool,
-- import/export). Two scopes: account (shared) and profile (per character / role).
-- A profile = a preset id + only the values the player (or AI) changed ("deltas").
local _, ns = ...
local S = { schema = {}, list = {} }
ns.Settings = S

S.VERSION = 1
S.migrations = {} -- [toVersion] = function(db) ... end

-- def = { default, type = "number"|"boolean"|"string"|"color"|"choice", min, max, step, choices = {...},
--         label, desc, basic = true|false, module = "ActionBars", account = true|nil }
function S.Define(path, def)
	assert(def.default ~= nil and def.type, "setting needs default + type: " .. path)
	def.path = path
	S.schema[path] = def
	table.insert(S.list, def)
	return def
end

local function NewProfile(preset)
	return { preset = preset or "MELEE", deltas = {}, movers = {} }
end

function S.Load()
	ROBUI_DB = ROBUI_DB or {}
	local db = ROBUI_DB
	db.version = db.version or S.VERSION
	for v = db.version + 1, S.VERSION do
		if S.migrations[v] then S.migrations[v](db) end
		db.version = v
	end
	db.account = db.account or {}
	db.profiles = db.profiles or {}
	db.chars = db.chars or {}
	local key = ns.Forever.PlayerKey()
	S.charKey = key
	if not db.chars[key] then
		db.chars[key] = key
	end
	S.SelectProfile(db.chars[key])
end

function S.SelectProfile(name, preset)
	local db = ROBUI_DB
	db.profiles[name] = db.profiles[name] or NewProfile(preset or (ns.Presets and ns.Presets.Suggest()))
	db.chars[S.charKey] = name
	S.profileName, S.profile = name, db.profiles[name]
end

function S.ProfileNames()
	local out = {}
	for n in pairs(ROBUI_DB.profiles) do out[#out + 1] = n end
	table.sort(out)
	return out
end

-- value without the player's change: preset value, else schema default
function S.Base(path)
	local def = S.schema[path]
	if def and def.account then return def.default end
	local pv = ns.Presets and ns.Presets.Value(S.profile and S.profile.preset, path)
	if pv ~= nil then return pv end
	return def and def.default
end

function S.Get(path)
	local def = S.schema[path]
	if def and def.account then
		local v = ROBUI_DB and ROBUI_DB.account[path]
		if v ~= nil then return v end
		return def.default
	end
	local d = S.profile and S.profile.deltas[path]
	if d ~= nil then return d end
	return S.Base(path)
end

function S.Validate(path, value)
	local def = S.schema[path]
	if not def then return nil, "unknown setting " .. tostring(path) end
	local t = def.type
	if t == "number" then
		value = tonumber(value)
		if not value then return nil, path .. " needs a number" end
		if def.min and value < def.min then value = def.min end
		if def.max and value > def.max then value = def.max end
	elseif t == "boolean" then
		if type(value) == "string" then value = (value == "true" or value == "on" or value == "1") end
		value = not not value
	elseif t == "choice" then
		local ok = false
		for _, c in ipairs(def.choices or {}) do if c == value then ok = true end end
		if not ok then return nil, ("%s must be one of: %s"):format(path, table.concat(def.choices or {}, ", ")) end
	elseif t == "color" then
		if type(value) ~= "table" or #value < 3 then return nil, path .. " needs {r,g,b}" end
		value = { tonumber(value[1]) or 0, tonumber(value[2]) or 0, tonumber(value[3]) or 0, tonumber(value[4]) or 1 }
	elseif t == "string" then
		value = tostring(value)
	end
	return value
end

local function Same(a, b)
	if type(a) == "table" and type(b) == "table" then
		for i = 1, 4 do if (a[i] or 1) ~= (b[i] or 1) then return false end end
		return true
	end
	return a == b
end

S.dirty = {}
function S.Set(path, value)
	local v, err = S.Validate(path, value)
	if v == nil then return nil, err end
	local def = S.schema[path]
	if def.account then
		ROBUI_DB.account[path] = (not Same(v, def.default)) and v or nil
	else
		S.profile.deltas[path] = (not Same(v, S.Base(path))) and v or nil
	end
	if def.module then S.dirty[def.module] = true end
	ns:Fire("ROBUI_SETTING_CHANGED", path, v)
	return v
end

-- Apply many changes, then refresh each touched module once.
function S.SetMany(changes)
	local errors = {}
	for path, value in pairs(changes) do
		local _, err = S.Set(path, value)
		if err then errors[#errors + 1] = err end
	end
	S.RefreshDirty()
	return errors
end

function S.RefreshDirty()
	local touched = S.dirty
	S.dirty = {}
	for _, m in ipairs(ns.order) do
		if touched[m.name] and m.enabled and m.Refresh then
			ns.SecureQueue.Run(function() m:Refresh() end, "refresh:" .. m.name)
		end
	end
end

function S.SetPreset(preset)
	if not (ns.Presets and ns.Presets.list[preset]) then return nil, "unknown preset " .. tostring(preset) end
	S.profile.preset = preset
	for path in pairs(S.profile.deltas) do
		if Same(S.profile.deltas[path], S.Base(path)) then S.profile.deltas[path] = nil end
	end
	for _, def in ipairs(S.list) do if def.module then S.dirty[def.module] = true end end
	return preset
end

function S.Reset(module)
	for path in pairs(S.profile.deltas) do
		local def = S.schema[path]
		if not module or (def and def.module == module) then S.profile.deltas[path] = nil end
	end
	if module then S.dirty[module] = true else for _, def in ipairs(S.list) do if def.module then S.dirty[def.module] = true end end end
	S.RefreshDirty()
end

-- Everything for the AI / snapshot: schema summary + current values
function S.Export()
	local out = { profile = S.profileName, preset = S.profile and S.profile.preset, deltas = {}, movers = {} }
	for k, v in pairs(S.profile and S.profile.deltas or {}) do out.deltas[k] = v end
	for k, v in pairs(S.profile and S.profile.movers or {}) do out.movers[k] = v end
	return out
end

-- Core settings ----------------------------------------------------------------------------
S.Define("general.scale", { default = 0, type = "number", min = 0, max = 1.15, step = 0.01, account = true, basic = true,
	label = "UI scale", desc = "0 = automatic pixel-perfect scale for your screen", module = "Scale" })
S.Define("general.accent", { default = "class", type = "choice", choices = { "class", "blue", "teal", "gold", "white" }, basic = true,
	label = "Accent colour", desc = "Colour of borders on hover, selected tabs and highlights", module = "Style" })
S.Define("general.font", { default = "clean", type = "choice", choices = { "clean", "blizzard", "narrow" }, basic = true,
	label = "Font", module = "Style" })
S.Define("general.fontSize", { default = 12, type = "number", min = 9, max = 18, step = 1, basic = true, label = "Font size", module = "Style" })
S.Define("general.panelAlpha", { default = 0.9, type = "number", min = 0.3, max = 1, step = 0.05, label = "Panel opacity", module = "Style" })
S.Define("general.shadows", { default = true, type = "boolean", label = "Soft shadows", module = "Style" })
