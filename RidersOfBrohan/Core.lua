-- RidersOfBrohan: Core
-- Namespace, event bus, saved settings, chat / on-screen output.
-- The addon only READS game state and SHOWS guidance. It never moves, targets,
-- casts or otherwise acts for the player.

local ADDON, ns = ...
ns.name = ADDON
_G.RidersOfBrohan = ns -- handy for /dump RidersOfBrohan.Guide.current

local GetMeta = C_AddOns.GetAddOnMetadata
ns.version = (GetMeta and GetMeta(ADDON, "Version")) or "dev"

---------------------------------------------------------------------------
-- Defaults
---------------------------------------------------------------------------
ns.defaults = {
	enabled       = true,
	chat          = true,      -- coaching lines in chat
	banner        = true,      -- big on-screen text when the goal changes
	chatRepeat    = 45,        -- seconds before the same line may be printed again
	flightNudge   = true,      -- say when you walk past a flight master whose path you don't have (/rob flights off)
	travelNudge   = true,      -- one line when a new far target has a much faster way: flight or hearthstone (/rob travel off)
	blizzWaypoint = true,      -- also place the built-in map pin / super-track
	tomtomShim    = true,      -- let Questie's "Set TomTom Target" drive our arrow
	arrow = { shown = true, locked = false, point = "CENTER", x = 0, y = 280, scale = 1 }, -- above your head, out of the way
	arriveYards   = 12,
	autoRanks     = true,      -- swap action-bar spells to the newest rank you learn
	autoQuest     = true,      -- turn in quests once you open the NPC (Shift = manual)
	autoAccept    = false,     -- also auto-accept? off: you read the quest and click Accept
	autoSell      = true,      -- sell greys + sell-plan "vendor" items when you open a vendor
	autoRepair    = true,      -- repair at vendors that can
	crowdNudge    = true,      -- say when a kill/collect camp shows no progress for a while (/rob busy off)
	pins          = true,      -- world map pins from our quest data (needs RidersOfBrohan_Data)
	trackerOn     = false,     -- our quest tracker instead of Blizzard's (/rob tracker on)
	tracker       = { point = "TOPRIGHT", x = -60, y = -260 },
	-- the companion window (/rob panel): guide lines, lore, bag notes, next upgrades. While it's shown
	-- the guide's lines go there instead of chat (chatToo = true prints them in chat as well).
	panel         = { shown = true, point = "RIGHT", x = -30, y = 120, width = 300, chatToo = false, closed = {} },
	-- quest narration with the game's text-to-speech (/rob voice). read = "detail" (when you open a
	-- quest) or "accept"; voice = the narrator, an index into C_VoiceChat.GetTtsVoices(); male / female =
	-- the voices for male / female quest givers (nil = picked from the voice names); acted = quest givers
	-- speak in their own voice (false = everything in the narrator's); rate -10..10; volume 0..100.
	voice         = { on = false, rate = 0, volume = 100, read = "detail", chain = true, progress = true, turnin = true,
		acted = true, lore = true }, -- lore: the zone or town you enter, and the AI plan's words for a quest
	questTooltips = true,      -- quest progress lines on mob and item tooltips
	completionist = true,      -- do every at-level quest in the area you're in (/rob completionist off)
	nodes         = { herb = {}, mine = {} }, -- account-wide gathered node memory
}

ns.charDefaults = {
	mode     = "level",   -- "level" | "gather"
	questing = true,      -- questing mode: arrow + guidance (/rob questing on|off)
	gather   = "herb",    -- "herb" | "mine"
	skipped  = {},        -- [key] = time() skipped until
	snapshot = {},        -- state exported for the AI tools (written on /reload / logout)
	log      = {},        -- recent notable events for the AI tools
	seenNotes = nil,      -- Plan.updated value already shown
	errors   = {},        -- captured addon errors for the AI tools
	selftest = {},        -- last /rob selftest report
	loreHeard = {},       -- [zone or town] = true: its lore was read aloud (Narrator.lua)
	journal  = {},        -- [questID] = quests you opened/accepted/handed in, with their text (Narrator.lua)
}

-- Guidance is live only when the addon is on AND questing mode is on
function ns.Active() return ns.db and ns.db.enabled and (not ns.char or ns.char.questing ~= false) end

local function CopyDefaults(src, dst)
	if type(dst) ~= "table" then dst = {} end
	for k, v in pairs(src) do
		if type(v) == "table" then
			dst[k] = CopyDefaults(v, dst[k])
		elseif dst[k] == nil then
			dst[k] = v
		end
	end
	return dst
end
ns.CopyDefaults = CopyDefaults

---------------------------------------------------------------------------
-- Event bus: ns:On("EVENT", fn) - multiple listeners per event
---------------------------------------------------------------------------
local frame = CreateFrame("Frame")
ns.frame = frame
local handlers = {}
ns.badEvents = {} -- events this client doesn't know (reported by /rob selftest)

local owners = {} -- owners[event][i] = "EVENT (Module)" for /rob perf, read once at registration

-- The module file that called ns:On, from the stack (registration only; nil when it can't tell)
local function Caller()
	local stack = debugstack and debugstack(2, 4, 0) or ""
	for name in tostring(stack):gmatch("([%w_]+)%.lua") do
		if name ~= "Core" then return name end
	end
	return nil
end

function ns:On(event, fn)
	if not handlers[event] then
		handlers[event], owners[event] = {}, {}
		if not event:find("^CG_") then
			local ok = pcall(frame.RegisterEvent, frame, event)
			if not ok then table.insert(ns.badEvents, event) end
		end
	end
	table.insert(handlers[event], fn)
	local who = Caller()
	table.insert(owners[event], who and (event .. " (" .. who .. ")") or event)
end

-- Error capture: errors are kept (deduplicated) in RidersOfBrohanCharDB.errors so
-- the AI tools can read them after /rob sync. Printed once per session in chat.
local seenErr = {}
local function Traceback(err)
	local stack = debugstack and debugstack(2, 6, 0) or ""
	return tostring(err) .. "\n" .. stack
end
ns.Traceback = Traceback

function ns.Error(where, err)
	local msg = tostring(err):match("^[^\n]*")
	local key = where .. ":" .. msg
	if ns.char then
		local list = ns.char.errors
		local e = list[key]
		if e then
			e.count, e.last = e.count + 1, time()
		else
			list[key] = { where = where, msg = tostring(err), count = 1, first = time(), last = time(), version = ns.version }
			ns.Prune(list, ns.ERRORS_MAX, "last")
		end
	end
	if not seenErr[key] then
		seenErr[key] = true
		DEFAULT_CHAT_FRAME:AddMessage("|cffff5555Riders of Brohan error|r (" .. where .. "): " .. msg .. " |cff999999- saved for your AI, /rob sync to send|r")
	end
end

-- run fn safely, recording any error under `where`
-- Plain Lua 5.1 xpcall can't forward arguments. Instead of a closure and a table per call (every
-- event, every timer), up to 10 arguments go through one reused table. Re-entrant: callN copies
-- fn and the arguments onto the stack before fn runs, so a nested call may overwrite them.
local unpack = unpack
local cf, cn, ca = nil, 0, {}
local function callN() local f = cf cf = nil return f(unpack(ca, 1, cn)) end
local function SafePlain(where, fn, ...)
	local n = select("#", ...)
	local ok, err
	if n <= 10 then
		cf, cn = fn, n
		ca[1], ca[2], ca[3], ca[4], ca[5], ca[6], ca[7], ca[8], ca[9], ca[10] = ...
		ok, err = xpcall(callN, Traceback)
	else
		local args = { ... }
		ok, err = xpcall(function() return fn(unpack(args, 1, n)) end, Traceback)
	end
	if not ok then ns.Error(where, err) end
	return ok
end

-- ns.Safe for one argument without building a closure and a table each call: for OnUpdate scripts,
-- which run every frame. Re-entrant: call1 reads sf/sa before fn runs.
local sf, sa
local function call1() return sf(sa) end
local function Safe1Plain(where, fn, a)
	sf, sa = fn, a
	local ok, err = xpcall(call1, Traceback)
	sf, sa = nil, nil
	if not ok then ns.Error(where, err) end
	return ok
end

-- Profiler (/rob perf, off by default): while on, ns.Safe / ns.Safe1 / event handlers are timed with
-- debugprofilestop (inclusive: a nested call counts in both). While off these are the plain functions
-- above: no wrapper, no clock read. debugprofilestart is never called (other addons use the clock).
local Perf = { on = false, stats = {}, since = nil }
ns.Perf = Perf
ns._SafePlain, ns._Safe1Plain = SafePlain, Safe1Plain -- for the test that profiling off adds nothing

local function Record(key, ms)
	local s = Perf.stats[key]
	if not s then s = { ms = 0, n = 0, max = 0 } Perf.stats[key] = s end
	s.ms, s.n = s.ms + ms, s.n + 1
	if ms > s.max then s.max = ms end
end
Perf.Record = Record

local function SafeTimed(where, fn, ...)
	local t0 = debugprofilestop()
	local ok = SafePlain(where, fn, ...)
	Record(where, debugprofilestop() - t0)
	return ok
end
local function Safe1Timed(where, fn, a)
	local t0 = debugprofilestop()
	local ok = Safe1Plain(where, fn, a)
	Record(where, debugprofilestop() - t0)
	return ok
end

ns.Safe, ns.Safe1 = SafePlain, Safe1Plain

-- on = true / false; returns whether it could be turned on (needs the client's debugprofilestop)
function Perf.Set(on)
	on = on and type(debugprofilestop) == "function" or false
	Perf.on = on
	ns.Safe, ns.Safe1 = on and SafeTimed or SafePlain, on and Safe1Timed or Safe1Plain
	if on and not Perf.since then Perf.since = GetTime() end
	return on
end
function Perf.Reset() Perf.stats, Perf.since = {}, Perf.on and GetTime() or nil end

-- A frame whose OnUpdate calls fn(elapsed) under ns.Safe1. Returns the frame.
function ns.OnTick(where, fn)
	local f = CreateFrame("Frame")
	f:SetScript("OnUpdate", function(_, e) ns.Safe1(where, fn, e) end)
	return f
end

-- fn wrapped for C_Timer callbacks and script handlers: errors are recorded under `where`.
function ns.Guard(where, fn)
	return function(...) return ns.Safe(where, fn, ...) end
end

function ns:Fire(event, ...)
	local list = handlers[event]
	if not list then return end
	if Perf.on then
		local who = owners[event]
		for i = 1, #list do
			local t0 = debugprofilestop()
			SafePlain(event, list[i], event, ...)
			Record(who[i] or event, debugprofilestop() - t0)
		end
		return
	end
	for i = 1, #list do
		SafePlain(event, list[i], event, ...)
	end
end

frame:SetScript("OnEvent", function(_, event, ...) ns:Fire(event, ...) end)

-- /rob perf report: rows sorted by total time, { key, ms, n, avg, max }, and per-module sums
-- ("EVENT (Module)" keys roll up under Module, other keys under their own name). (tested)
function Perf.Rows()
	local rows, mods = {}, {}
	for key, st in pairs(Perf.stats) do
		rows[#rows + 1] = { key = key, ms = st.ms, n = st.n, avg = st.n > 0 and st.ms / st.n or 0, max = st.max }
		local mod = key:match("%(([%w_]+)%)$") or key
		local m = mods[mod] or { key = mod, ms = 0, n = 0 }
		m.ms, m.n = m.ms + st.ms, m.n + st.n
		mods[mod] = m
	end
	local list = {}
	for _, m in pairs(mods) do list[#list + 1] = m end
	local function byMs(a, b) if a.ms ~= b.ms then return a.ms > b.ms end return a.key < b.key end
	table.sort(rows, byMs)
	table.sort(list, byMs)
	return rows, list
end

-- One line for /rob selftest: total time, calls and the busiest module since profiling started
function Perf.Summary()
	if not Perf.on then return "off" end
	local rows, mods = Perf.Rows()
	local ms, n = 0, 0
	for _, r in ipairs(rows) do ms, n = ms + r.ms, n + r.n end
	local secs = Perf.since and math.max(1, GetTime() - Perf.since) or 1
	local top = mods[1]
	return ("on %ds: %.1f ms in %d calls (%.2f ms/s)%s"):format(math.floor(secs), ms, n, ms / secs,
		top and (", busiest " .. top.key .. " " .. ("%.1f ms"):format(top.ms)) or "")
end

---------------------------------------------------------------------------
-- Output
---------------------------------------------------------------------------
local PREFIX = "|cffc8a050Riders of Brohan|r: "
local lastSaid = {}

function ns.Print(msg)
	DEFAULT_CHAT_FRAME:AddMessage(PREFIX .. tostring(msg))
end

function ns.Debug(msg)
	if ns.db and ns.db.debug then
		DEFAULT_CHAT_FRAME:AddMessage("|cff888888CG debug: " .. tostring(msg) .. "|r")
	end
end

-- Coaching line. Deduplicated so the same advice isn't spammed.
function ns.Say(msg, key, force)
	if not (ns.db and ns.db.chat) then return end
	key = key or msg
	local now = GetTime()
	if not force and lastSaid[key] and now - lastSaid[key] < (ns.db.chatRepeat or 45) then return end
	lastSaid[key] = now
	if ns.Panel and ns.Panel.Take and ns.Panel.Take(msg) then return end
	ns.Print(msg)
end

-- Big centre-screen text (like a raid warning, only visible to you)
function ns.Banner(msg)
	if not (ns.db and ns.db.banner) then return end
	-- RaidWarningUtil (Blizzard_RaidWarning) replaced RaidNotice_AddMessage, which now only
	-- lives on as a deprecated shim. Fall back to the red error-text line if it isn't there.
	local color = ChatTypeInfo and ChatTypeInfo.SYSTEM or { r = 1, g = 0.82, b = 0 }
	if not (RaidWarningUtil and pcall(RaidWarningUtil.AddMessage, msg, color)) then
		UIErrorsFrame:AddMessage(msg, 1, 0.82, 0)
	end
end

-- SavedVariables caps: lists that grow with play are trimmed so the file (and the load screen) stays
-- small. The AI tools read the newest entries only (game.py / read_state.py: last 40 log rows).
ns.LOG_MAX, ns.ERRORS_MAX = 200, 50

-- Keep at most max entries of a keyed table, dropping the lowest t[k][field] first. Returns how
-- many were dropped. (tested)
function ns.Prune(t, max, field)
	if type(t) ~= "table" then return 0 end
	local keys = {}
	for k, v in pairs(t) do keys[#keys + 1] = { k = k, v = type(v) == "table" and tonumber(v[field]) or 0 } end
	if #keys <= max then return 0 end
	table.sort(keys, function(a, b) return a.v < b.v end)
	local drop = #keys - max
	for i = 1, drop do t[keys[i].k] = nil end
	return drop
end

-- Drop /rob skip entries that have run out (they are only ever written, never read once expired)
function ns.PruneSkipped(skipped, now)
	local n = 0
	for k, untilT in pairs(skipped or {}) do
		if type(untilT) ~= "number" or untilT <= now then skipped[k] = nil n = n + 1 end
	end
	return n
end

-- Append to the log the AI tools read between sessions
function ns.Log(kind, text)
	if not ns.char then return end
	local log = ns.char.log
	log[#log + 1] = { t = time(), kind = kind, text = text, level = UnitLevel("player"), zone = GetZoneText() }
	while #log > ns.LOG_MAX do table.remove(log, 1) end
end

function ns.Money(copper)
	copper = math.floor(tonumber(copper) or 0)
	local g, s, c = math.floor(copper / 10000), math.floor(copper / 100) % 100, copper % 100
	if g > 0 then return string.format("%dg %02ds", g, s) end
	if s > 0 then return string.format("%ds %02dc", s, c) end
	return c .. "c"
end

---------------------------------------------------------------------------
-- Lifecycle
---------------------------------------------------------------------------
ns:On("ADDON_LOADED", function(_, name)
	if name ~= ADDON then return end
	RidersOfBrohanDB = CopyDefaults(ns.defaults, RidersOfBrohanDB)
	RidersOfBrohanCharDB = CopyDefaults(ns.charDefaults, RidersOfBrohanCharDB)
	ns.db, ns.char = RidersOfBrohanDB, RidersOfBrohanCharDB
	-- older versions could leave these past their caps
	ns.PruneSkipped(ns.char.skipped, time())
	ns.Prune(ns.char.errors, ns.ERRORS_MAX, "last")
	while #ns.char.log > ns.LOG_MAX do table.remove(ns.char.log, 1) end
	-- one-time move: the old default spot (170) sat in the way; only if the player never moved it
	local a = ns.db.arrow
	if not ns.db.arrowRaised then
		if a.point == "CENTER" and a.x == 0 and a.y == 170 then a.y = 280 end
		ns.db.arrowRaised = true
	end
	ns:Fire("CG_INIT")
end)

ns:On("PLAYER_LOGIN", function()
	ns:Fire("CG_READY")
	-- one line: where the tips go (the companion window when it's shown, else chat) and how to get help
	local where = ns.db.panel and ns.db.panel.shown and " Tips show in the guide window (|cffffff00/rob panel|r hides it)." or ""
	ns.Print(("v%s loaded. I'll point the way - you do the driving.%s |cffffff00/rob help|r for commands."):format(ns.version, where))
end)
