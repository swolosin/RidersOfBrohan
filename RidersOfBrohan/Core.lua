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
		acted = true },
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

function ns:On(event, fn)
	if not handlers[event] then
		handlers[event] = {}
		if not event:find("^CG_") then
			local ok = pcall(frame.RegisterEvent, frame, event)
			if not ok then table.insert(ns.badEvents, event) end
		end
	end
	table.insert(handlers[event], fn)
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
		end
	end
	if not seenErr[key] then
		seenErr[key] = true
		DEFAULT_CHAT_FRAME:AddMessage("|cffff5555Riders of Brohan error|r (" .. where .. "): " .. msg .. " |cff999999- saved for your AI, /rob sync to send|r")
	end
end

-- run fn safely, recording any error under `where`
-- (plain Lua 5.1 xpcall can't forward arguments, so wrap them in a closure)
local unpack = unpack
function ns.Safe(where, fn, ...)
	local n, args = select("#", ...), { ... }
	local ok, err = xpcall(function() return fn(unpack(args, 1, n)) end, Traceback)
	if not ok then ns.Error(where, err) end
	return ok
end

-- ns.Safe for one argument without building a closure and a table each call: for OnUpdate scripts,
-- which run every frame. Re-entrant: call1 reads sf/sa before fn runs.
local sf, sa
local function call1() return sf(sa) end
function ns.Safe1(where, fn, a)
	sf, sa = fn, a
	local ok, err = xpcall(call1, Traceback)
	sf, sa = nil, nil
	if not ok then ns.Error(where, err) end
	return ok
end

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
	for i = 1, #list do
		ns.Safe(event, list[i], event, ...)
	end
end

frame:SetScript("OnEvent", function(_, event, ...) ns:Fire(event, ...) end)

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

-- Append to the log the AI tools read between sessions
function ns.Log(kind, text)
	if not ns.char then return end
	local log = ns.char.log
	log[#log + 1] = { t = time(), kind = kind, text = text, level = UnitLevel("player"), zone = GetZoneText() }
	while #log > 200 do table.remove(log, 1) end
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
