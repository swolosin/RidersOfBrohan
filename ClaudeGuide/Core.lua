-- ClaudeGuide: Core
-- Namespace, event bus, saved settings, chat / on-screen output.
-- The addon only READS game state and SHOWS guidance. It never moves, targets,
-- casts or otherwise acts for the player.

local ADDON, ns = ...
ns.name = ADDON
_G.ClaudeGuide = ns -- handy for /dump ClaudeGuide.Guide.current

local GetMeta = (C_AddOns and C_AddOns.GetAddOnMetadata) or _G.GetAddOnMetadata
ns.version = (GetMeta and GetMeta(ADDON, "Version")) or "dev"

---------------------------------------------------------------------------
-- Defaults
---------------------------------------------------------------------------
ns.defaults = {
	enabled       = true,
	chat          = true,      -- coaching lines in chat
	banner        = true,      -- big on-screen text when the goal changes
	chatRepeat    = 45,        -- seconds before the same line may be printed again
	blizzWaypoint = true,      -- also place the built-in map pin / super-track
	tomtomShim    = true,      -- let Questie's "Set TomTom Target" drive our arrow
	arrow = { shown = true, locked = false, point = "CENTER", x = 0, y = 170, scale = 1 },
	arriveYards   = 12,
	nodes         = { herb = {}, mine = {} }, -- account-wide gathered node memory
}

ns.charDefaults = {
	mode     = "level",   -- "level" | "gather"
	gather   = "herb",    -- "herb" | "mine"
	skipped  = {},        -- [key] = time() skipped until
	snapshot = {},        -- state exported for Claude Code (written on /reload / logout)
	log      = {},        -- recent notable events for Claude Code
	seenNotes = nil,      -- ClaudeNotes.updated value already shown
}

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

function ns:On(event, fn)
	if not handlers[event] then
		handlers[event] = {}
		if not event:find("^CG_") then
			local ok = pcall(frame.RegisterEvent, frame, event)
			if not ok then ns.Debug("event not available: " .. event) end
		end
	end
	table.insert(handlers[event], fn)
end

function ns:Fire(event, ...)
	local list = handlers[event]
	if not list then return end
	for i = 1, #list do
		local ok, err = pcall(list[i], event, ...)
		if not ok then ns.Debug(event .. ": " .. tostring(err)) end
	end
end

frame:SetScript("OnEvent", function(_, event, ...) ns:Fire(event, ...) end)

---------------------------------------------------------------------------
-- Output
---------------------------------------------------------------------------
local PREFIX = "|cffd97757Claude|r|cffe8c39eGuide|r: "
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
	ns.Print(msg)
end

-- Big centre-screen text (like a raid warning, only visible to you)
function ns.Banner(msg)
	if not (ns.db and ns.db.banner) then return end
	if RaidNotice_AddMessage and RaidWarningFrame and ChatTypeInfo then
		pcall(RaidNotice_AddMessage, RaidWarningFrame, msg, ChatTypeInfo["SYSTEM"] or { r = 1, g = 0.82, b = 0 })
	elseif UIErrorsFrame then
		UIErrorsFrame:AddMessage(msg, 1, 0.82, 0)
	end
end

-- Append to the log Claude Code reads between sessions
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
	ClaudeGuideDB = CopyDefaults(ns.defaults, ClaudeGuideDB)
	ClaudeGuideCharDB = CopyDefaults(ns.charDefaults, ClaudeGuideCharDB)
	ns.db, ns.char = ClaudeGuideDB, ClaudeGuideCharDB
	ns:Fire("CG_INIT")
end)

ns:On("PLAYER_LOGIN", function()
	ns:Fire("CG_READY")
	ns.Print(("v%s loaded. |cffffff00/cg|r for commands. I'll point the way - you do the driving."):format(ns.version))
end)
