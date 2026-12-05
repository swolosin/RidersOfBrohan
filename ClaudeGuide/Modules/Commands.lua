-- ClaudeGuide: /cg slash commands
local _, ns = ...

local function Help()
	local lines = {
		"|cffffff00/cg|r - this help",
		"|cffffff00/cg next|r - repeat what to do now   |cffffff00/cg skip|r - skip current goal (5 min)",
		"|cffffff00/cg level|r - leveling mode   |cffffff00/cg herb|r / |cffffff00/cg mine|r - gathering mode",
		"|cffffff00/cg way [zone] x y [title]|r - point the arrow somewhere   |cffffff00/cg clear|r - drop it",
		"|cffffff00/cg route|r - leveling route   |cffffff00/cg dungeons|r - dungeons for your level",
		"|cffffff00/cg ah|r - what's worth selling (Auctionator prices)",
		"|cffffff00/cg sync|r - save your state for Claude Code (reloads UI)   |cffffff00/cg selftest|r - check everything works",
		"|cffffff00/cg arrow lock|unlock|reset|hide|show|scale <n>|r",
		"|cffffff00/cg chat on|off|r, |cffffff00/cg banner on|off|r, |cffffff00/cg pin on|off|r (Blizzard map pin), |cffffff00/cg on|off|r",
	}
	for _, l in ipairs(lines) do ns.Print(l) end
end

local function OnOff(v) return v == "on" or v == "1" or v == "true" end

local function Way(rest)
	-- "/cg way 45.2 60.1 Some title" or "/cg way Westfall 45.2 60.1 Title"
	local zone, x, y, title = rest:match("^(.-)%s*([%d%.]+)[%s,]+([%d%.]+)%s*(.*)$")
	if not x then ns.Print("Usage: /cg way [zone] x y [title]") return end
	local mapID
	if zone and zone ~= "" then
		mapID = ns.Map.IdByName(zone)
		if not mapID then ns.Print("Unknown zone: " .. zone) return end
	else
		mapID = ns.Map.ZoneOf(ns.Map.PlayerPos())
	end
	ns.Guide:SetManual({ mapID = mapID, x = tonumber(x) / 100, y = tonumber(y) / 100, title = (title ~= "" and title) or ("%s, %s"):format(x, y) })
end

local function Route()
	local faction = UnitFactionGroup("player")
	local level = UnitLevel("player")
	ns.Print(("|cffffd100%s leveling route|r (you are %d):"):format(faction, level))
	for _, s in ipairs(ns.Routes[faction] or {}) do
		local mark = (level >= s.min and level <= s.max) and "|cff00ff00>|r " or "  "
		ns.Print(("%s%d-%d: %s"):format(mark, s.min, s.max, table.concat(s.zones, ", "):gsub("@start, ", "")))
	end
end

local function Dungeons()
	local level, faction = UnitLevel("player"), UnitFactionGroup("player")
	ns.Print("Dungeons near your level:")
	for _, d in ipairs(ns.Dungeons) do
		if (not d.faction or d.faction == faction) and level >= d.min - 3 and level <= d.max then
			local here = level >= d.best[1] and level <= d.best[2]
			ns.Print(("  %s%s|r %d-%d (best %d-%d)%s - %s"):format(here and "|cff00ff00" or "|cffcccccc", d.name, d.min, d.max, d.best[1], d.best[2], d.new and " |cffd97757new|r" or "", d.where))
		end
	end
end

local Handle

SLASH_CLAUDEGUIDE1, SLASH_CLAUDEGUIDE2 = "/cg", "/claudeguide"
SlashCmdList.CLAUDEGUIDE = function(msg) ns.Safe("/cg " .. tostring(msg), Handle, msg) end

Handle = function(msg)
	msg = strtrim(msg or "")
	local cmd, rest = msg:match("^(%S*)%s*(.-)$")
	cmd = (cmd or ""):lower()
	local db, char = ns.db, ns.char

	if cmd == "" or cmd == "help" then Help()
	elseif cmd == "next" then ns.Guide:Recompute() ns.Guide:Announce(true)
	elseif cmd == "skip" then ns.Guide:Skip()
	elseif cmd == "level" then char.mode = "level" ns.Print("Leveling mode.") ns.Guide:Recompute()
	elseif cmd == "herb" or cmd == "mine" then
		char.mode, char.gather = "gather", cmd
		ns.Print(cmd == "herb" and "Herbalism mode - I'll lead you to herbs." or "Mining mode - I'll lead you to ore.")
		ns.Guide:Recompute()
	elseif cmd == "way" then Way(rest)
	elseif cmd == "clear" then ns.Guide:ClearManual()
	elseif cmd == "route" then Route()
	elseif cmd == "dungeons" then Dungeons()
	elseif cmd == "ah" then ns.Auction.Report(false)
	elseif cmd == "selftest" or cmd == "test" then ns.SelfTest.Print()
	elseif cmd == "sync" then
		ns.Safe("selftest", ns.SelfTest.Run)
		ns.State.Snapshot()
		ns.Print("Saving state + self-test for Claude Code and reloading...")
		ReloadUI()
	elseif cmd == "status" then
		local s = ns.State.Snapshot()
		ns.Print(("Mode %s. Questie %s. Auctionator %s. Goal: %s"):format(char.mode, s.questie and "ready" or "not ready",
			ns.Auction and _G.Auctionator and "yes" or "no", ns.Guide.current and ns.Guide.current.title or "none"))
	elseif cmd == "arrow" then
		local sub, arg = rest:match("^(%S*)%s*(.-)$")
		if sub == "lock" then db.arrow.locked = true
		elseif sub == "unlock" then db.arrow.locked = false ns.Print("Shift-drag the arrow to move it.")
		elseif sub == "reset" then db.arrow.point, db.arrow.x, db.arrow.y, db.arrow.scale = "CENTER", 0, 170, 1
		elseif sub == "hide" then db.arrow.shown = false
		elseif sub == "show" then db.arrow.shown = true
		elseif sub == "scale" then db.arrow.scale = math.max(0.4, math.min(3, tonumber(arg) or 1))
		end
		ns.Arrow.ApplySettings()
		ns.Guide:Recompute()
	elseif cmd == "chat" then db.chat = OnOff(rest) ns.Print("Chat coaching " .. (db.chat and "on" or "off"))
	elseif cmd == "banner" then db.banner = OnOff(rest) ns.Print("Banner " .. (db.banner and "on" or "off"))
	elseif cmd == "pin" then db.blizzWaypoint = OnOff(rest) ns.Print("Blizzard map pin " .. (db.blizzWaypoint and "on" or "off"))
	elseif cmd == "on" or cmd == "off" then db.enabled = cmd == "on" ns.Guide:Recompute() ns.Arrow.ApplySettings() ns.Print(db.enabled and "Enabled." or "Disabled.")
	elseif cmd == "debug" then db.debug = not db.debug ns.Print("Debug " .. (db.debug and "on" or "off"))
	else Help() end
end
