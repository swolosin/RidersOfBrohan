-- RidersOfBrohan: other addons that do the same window chores as ours (Automation.lua). Two addons
-- turning in the same quest or selling the same bag at once click over each other: a reward taken
-- twice, "item is locked" errors, a quest accepted that you meant to read. At login we look at which
-- of the usual suspects are loaded and, where their settings can be read safely, whether the chore is
-- switched on there, and say it ONCE with the command that switches ours off. We never change
-- another addon's settings: only read their saved tables, defensively (pcall + type checks).
--
-- Sources for the option names (public source, read 2026-12-12; UNCONFIRMED on the builds Forever
-- players run, so an unreadable or renamed option falls back to "the addon is loaded"):
--   Questie: QuestieOptionsDefaults.lua - profile.autocomplete, profile.autoAccept.enabled (older
--     builds: profile.autoaccept), read through Questie.db (AceDB).
--   Leatrix Plus: Leatrix_Plus.lua - LeaPlusDB AutomateQuests (+ AutoQuestAvailable /
--     AutoQuestCompleted, default "On"), AutoSellJunk, AutoRepairGear, values "On" / "Off".
--   AutoTurnIn (lure/AutoTurnIn): Defaults.lua - AutoTurnIn.db.profile enabled, completeonly,
--     sell_junk (2 = sell), auto_repair.
--   RestedXP (RXPGuides): SettingsPanel.lua - AceDB "RXPSettings": enableQuestAutomation (default
--     true), autoSellJunk (default off). Its settings object is private, so we read the raw saved
--     table: profileKeys["Name - Realm"] (else "Default") -> profiles[name].
--   Zygor, Guidelime: option names UNCONFIRMED, reported as "may" when loaded.
local _, ns = ...

local Clash = {}
ns.Clash = Clash

-- Our chores, in the order the line lists them, with the command that switches each one off.
Clash.CHORES = {
	{ key = "turnin", label = "quest turn-in", off = "/rob autoquest off" },
	{ key = "accept", label = "quest accept", off = "/rob autoaccept off" },
	{ key = "sell", label = "vendor selling", off = "/rob autosell off" },
	{ key = "repair", label = "repair", off = "/rob autorepair off" },
}

local function T(v) return type(v) == "table" and v or nil end

-- AceDB's raw saved table -> the profile table this character uses (or nil)
function Clash.AceProfile(sv, charKey)
	sv = T(sv)
	if not sv then return nil end
	local keys, profiles = T(sv.profileKeys), T(sv.profiles)
	if not profiles then return nil end
	local name = keys and type(keys[charKey]) == "string" and keys[charKey] or "Default"
	return T(profiles[name]) or {} -- no entry yet: every option is at its default
end

-- An option that is true / false / nil (= couldn't read it)
local function Bool(v) if v == true or v == false then return v end end
local function OnOffStr(v) if v == "On" then return true elseif v == "Off" then return false end end

-- Every addon we know about: folder names (C_AddOns.IsAddOnLoaded), a label for the chat line,
-- the chores it can do, and read(G, charKey) -> { turnin=, accept=, sell=, repair= } with true /
-- false / nil per chore (nil = unknown), or nil when nothing could be read.
Clash.ADDONS = {
	{ folders = { "Questie" }, label = "Questie", can = { turnin = true, accept = true },
		read = function(G)
			local q = T(G.Questie)
			local p = q and T(q.db) and T(q.db.profile)
			if not p then return nil end
			local aa = p.autoAccept
			local accept = T(aa) and Bool(aa.enabled)
			if accept == nil then accept = Bool(p.autoaccept) end
			return { turnin = Bool(p.autocomplete), accept = accept }
		end },
	{ folders = { "Leatrix_Plus" }, label = "Leatrix Plus", can = { turnin = true, accept = true, sell = true, repair = true },
		read = function(G)
			local db = T(G.LeaPlusDB)
			if not db then return nil end
			local auto = OnOffStr(db.AutomateQuests)
			local function sub(k) -- the sub-options default to "On"
				if auto == nil then return nil end
				return auto and db[k] ~= "Off"
			end
			return { turnin = sub("AutoQuestCompleted"), accept = sub("AutoQuestAvailable"),
				sell = OnOffStr(db.AutoSellJunk), repair = OnOffStr(db.AutoRepairGear) }
		end },
	{ folders = { "AutoTurnIn" }, label = "AutoTurnIn", can = { turnin = true, accept = true, sell = true, repair = true },
		read = function(G)
			local a = T(G.AutoTurnIn)
			local p = a and T(a.db) and T(a.db.profile)
			if not p then return nil end
			local on = Bool(p.enabled)
			if on == false then return { turnin = false, accept = false, sell = false, repair = false } end
			local function also(v) if on == nil then return nil end return v end
			local accept, sell
			if Bool(p.completeonly) ~= nil then accept = not p.completeonly end -- "turn in only"
			if p.sell_junk ~= nil then sell = p.sell_junk == 2 end
			return { turnin = on, accept = also(accept), sell = also(sell), repair = also(Bool(p.auto_repair)) }
		end },
	{ folders = { "RXPGuides" }, label = "RestedXP", can = { turnin = true, accept = true, sell = true },
		read = function(G, charKey)
			local p = Clash.AceProfile(G.RXPSettings, charKey)
			if not p then return nil end
			local quests = p.enableQuestAutomation ~= false -- default true
			return { turnin = quests, accept = quests, sell = p.autoSellJunk == true }
		end },
	{ folders = { "ZygorGuidesViewer", "ZygorGuidesViewerClassic" }, label = "Zygor Guides", can = { turnin = true, accept = true } },
	{ folders = { "Guidelime" }, label = "Guidelime", can = { turnin = true, accept = true } },
}

-- What's loaded and what we could read. isLoaded(folder) -> bool; G = the global table.
-- Returns { { label, can, opts } } (opts nil = settings not readable).
function Clash.Read(isLoaded, G, charKey)
	local out = {}
	for _, a in ipairs(Clash.ADDONS) do
		local loaded = false
		for _, f in ipairs(a.folders) do
			local ok, yes = pcall(isLoaded, f)
			if ok and yes then loaded = true break end
		end
		if loaded then
			local opts
			if a.read then
				local ok, r = pcall(a.read, G, charKey)
				opts = ok and T(r) or nil
			end
			out[#out + 1] = { label = a.label, can = a.can, opts = opts }
		end
	end
	return out
end

-- Our chores that are on: { turnin=, accept=, sell=, repair= } from the saved settings
function Clash.Ours(db)
	if not (db and db.enabled) then return {} end
	return { turnin = db.autoQuest and true or false, accept = (db.autoQuest and db.autoAccept) and true or false,
		sell = db.autoSell and true or false, repair = db.autoRepair and true or false }
end

-- Pure (tested). others = Clash.Read's list; ours = Clash.Ours. Returns a list, one entry per chore
-- of ours that another addon also does: { key, label, off, sure = { labels }, maybe = { labels } }.
-- sure = their option is on; maybe = it can do the chore but we couldn't read the option.
function Clash.Find(others, ours)
	local out = {}
	for _, c in ipairs(Clash.CHORES) do
		if ours[c.key] then
			local sure, maybe = {}, {}
			for _, o in ipairs(others) do
				if o.can and o.can[c.key] then
					local v = o.opts and o.opts[c.key]
					if v == true then sure[#sure + 1] = o.label
					elseif v == nil then maybe[#maybe + 1] = o.label end
				end
			end
			if #sure + #maybe > 0 then
				out[#out + 1] = { key = c.key, label = c.label, off = c.off, sure = sure, maybe = maybe }
			end
		end
	end
	return out
end

-- The one chat line for Find's result, or nil when nothing overlaps (pure, tested)
function Clash.Message(found)
	if not (found and #found > 0) then return nil end
	local parts, offs = {}, {}
	for _, f in ipairs(found) do
		local names = {}
		for _, n in ipairs(f.sure) do names[#names + 1] = n end
		for _, n in ipairs(f.maybe) do names[#names + 1] = n .. " (maybe)" end
		parts[#parts + 1] = f.label .. ": " .. table.concat(names, ", ")
		offs[#offs + 1] = "|cffffff00" .. f.off .. "|r"
	end
	return ("Other addons do the same chores as ours (%s). Two at once can click over each other: switch ours off with %s, or switch theirs off in their own options."):format(
		table.concat(parts, "; "), table.concat(offs, ", "))
end

-- The live check: what's loaded right now against our settings. Returns found, others.
function Clash.Check()
	local isLoaded = C_AddOns and C_AddOns.IsAddOnLoaded
	if not isLoaded then return {}, {} end
	local charKey = (UnitName("player") or "?") .. " - " .. (GetRealmName() or "?")
	local others = Clash.Read(isLoaded, _G, charKey)
	return Clash.Find(others, Clash.Ours(ns.db)), others
end

-- One line for /rob selftest: ok (no overlap), detail
function Clash.SelfTest()
	local found, others = Clash.Check()
	local names = {}
	for _, o in ipairs(others) do names[#names + 1] = o.label .. (o.opts and "" or " (settings not readable)") end
	local detail = (#names > 0 and ("loaded: " .. table.concat(names, ", ")) or "none of Questie, Leatrix Plus, AutoTurnIn, RestedXP, Zygor, Guidelime loaded")
	if #found > 0 then
		local keys = {}
		for _, f in ipairs(found) do keys[#keys + 1] = f.label end
		detail = detail .. "; overlap with ours: " .. table.concat(keys, ", ")
	end
	return #found == 0, detail
end

-- Print the line (login: once; /rob clash: always, with an all-clear when nothing overlaps)
function Clash.Report(always)
	local found = Clash.Check()
	local msg = Clash.Message(found)
	if msg then
		ns.Print(msg)
		ns.Log("clash", msg)
	elseif always then
		ns.Print("No other addon is doing our quest or vendor chores.")
	end
	return found
end

-- After every addon has loaded and set up its saved settings (theirs initialise on their own
-- ADDON_LOADED / PLAYER_LOGIN), so wait a few seconds past login.
ns:On("CG_READY", function()
	C_Timer.After(6, ns.Guard("clash", function() if ns.db.enabled then Clash.Report(false) end end))
end)
