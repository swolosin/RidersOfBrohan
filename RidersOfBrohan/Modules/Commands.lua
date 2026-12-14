-- RidersOfBrohan: /rob slash commands
local _, ns = ...

-- /rob: the few commands you need to play. /rob help: all of them.
local function Start()
	for _, l in ipairs({
		"Start here:",
		"|cffffff00/rob next|r - what to do now   |cffffff00/rob skip|r - skip it for 5 minutes",
		"|cffffff00/rob wrong|r - nobody there or nothing drops: the arrow moves on",
		"|cffffff00/rob panel|r - the companion window   |cffffff00/rob voice on|r - quests and lore read aloud",
		"|cffffff00/rob ask <question>|r - ask your AI   |cffffff00/rob plan|r - have it write your next hour",
		"|cffffff00/rob off|r - silence everything   |cffffff00/rob help|r - every command",
	}) do ns.Print(l) end
end

local function Help()
	local lines = {
		"|cffffff00/rob|r - the few you need   |cffffff00/rob help|r - this list",
		"|cffffff00/rob next|r - repeat what to do now   |cffffff00/rob skip|r - skip current goal (5 min)",
		"|cffffff00/rob wrong [note]|r - the arrow's spot is wrong (nobody there, nothing drops): mark it, the arrow moves on (|cffffff00/rob wrong undo|r, |cffffff00list|r or |cffffff00clear|r)",
		"|cffffff00/rob level|r - leveling mode   |cffffff00/rob herb|r / |cffffff00/rob mine|r - gathering mode",
		"|cffffff00/rob way [zone] x y [title]|r - point the arrow somewhere   |cffffff00/rob clear|r - drop it",
		"|cffffff00/rob bars|r - preview the AI's bar/macro plan (empty slots only); |cffffff00/rob bars yes|r applies it",
		"|cffffff00/rob plan|r - ask the companion app for a new plan (syncs; /reload when it's ready)",
		"|cffffff00/rob questing on|off|r - questing mode (off hides the arrow; on re-syncs and finds your place in the plan)",
		"|cffffff00/rob quests|r - your quests ranked by XP   |cffffff00/rob ranks|r - put newest spell ranks on your bars",
		"|cffffff00/rob map focus|nearby|all|r - how busy the map is; |cffffff00/rob map herbs on|off|r gathering spots",
		"|cffffff00/rob extras on|off|r - quietly add good quests that are on your way",
		"|cffffff00/rob log|r - quest log space and what's worth dropping   |cffffff00/rob flights [on|off]|r - flight paths you're missing nearby, hearthstone",
		"|cffffff00/rob travel [on|off]|r - fastest way to the arrow's target: run or ride, a flight path you know, or your hearthstone",
		"|cffffff00/rob recipes [profession]|r - what to craft next, reagents, where to learn it",
		"|cffffff00/rob find <what>|r - nearest trainer, vendor, flight master, innkeeper...",
		"|cffffff00/rob ask <question>|r - ask your AI (answer after the next /reload)",
		"|cffffff00/rob panel|r - show/hide the companion window (|cffffff00/rob panel chat on|off|r also print its lines in chat, |cffffff00/rob panel reset|r)",
		"|cffffff00/rob tracker on|off|r - our quest tracker  |  |cffffff00/rob pins on|off|r - map pins",
		"|cffffff00/rob auto on|off|r - quest turn-in, vendor selling, repair, spell ranks (|cffffff00/rob autoquest|autoaccept|autosell|autorepair on|off|r)",
		"|cffffff00/rob clash|r - other addons doing the same chores (Questie, Leatrix Plus...)   |cffffff00/rob busy on|off|r - say when a camp shows no progress",
		"|cffffff00/rob cleanup|r - list quests not on your plan   |cffffff00/rob cleanup yes|r - abandon them",
		"|cffffff00/rob route|r - leveling route   |cffffff00/rob dungeons|r - dungeons for your level",
		"|cffffff00/rob camp|r - what camping can do for you now (campfire, your profession's object, rested XP)",
		"|cffffff00/rob prof|r - professions: when to train the next rank, skills behind your level, free slots",
		"|cffffff00/rob train|r - class training: what's trainable now and next, its cost, your gold, the riding goal, the nearest trainer",
		"|cffffff00/rob class|r - class quests worth the trip (pet, totems, stances, forms) and class tips",
		"|cffffff00/rob party|r - what grouping changes: shared kills, per-player quest drops, level gaps and XP",
		"|cffffff00/rob completionist on|off|r - take every at-level quest in your area (on) or only the best XP",
		"|cffffff00/rob ah|r - what's worth selling; at the AH, click an item and the form is filled in",
		"|cffffff00/rob voice on|off|test|voices|narrator <n>|male <n>|female <n>|lore on|off|r - read quests and lore aloud   |cffffff00/rob story|r - your quest's chain and how you got here",
		"|cffffff00/rob sync|r - save your state for your AI (reloads UI)   |cffffff00/rob selftest|r - check everything works",
		"|cffffff00/rob perf on|off|reset|r - time the addon's own work (off by default)   |cffffff00/rob perf|r - show where the time went",
		"|cffffff00/rob arrow lock|unlock|reset|hide|show|scale <n>|r",
		"|cffffff00/rob chat on|off|r, |cffffff00/rob banner on|off|r, |cffffff00/rob pin on|off|r (Blizzard map pin), |cffffff00/rob on|off|r",
	}
	for _, l in ipairs(lines) do ns.Print(l) end
end

-- /rob voice [on|off|test|stop|voices|narrator N|male N|female N|acted on|off|speed N|volume N|read open|read accept|chain on|off|lore on|off]
local function Voice(rest)
	local N, c = ns.Narrator, ns.db.voice
	local r = rest:lower()
	local word, n = r:match("^(%a+)%s*(%-?%d*)$")
	n = tonumber(n)
	if r == "on" or r == "off" then
		c.on = (r == "on")
		if c.on then N.Say({ "Quest voice on. I'll read quests when you open them." }, true) N.LoreSoon() else N.Stop() end
	elseif r == "test" then
		local was = c.on
		c.on = true
		N.Say({ "I'm your narrator. I read titles, your task and the chain." }, true)
		if c.acted ~= false then
			N.Say({ "And I speak for the men who give you quests." }, false, 2)
			N.Say({ "And I speak for the women." }, false, 3)
		end
		c.on = was
		if not N.api then ns.Print("No speech from this client: " .. tostring(N.apiError or "no C_VoiceChat.SpeakText")) end
	elseif r == "stop" or r == "skip" then N.Stop()
	elseif r == "voices" then
		local tag = { [2] = " (male)", [3] = " (female)" }
		for i, v in ipairs(N.Voices()) do ns.Print(("  %d: %s%s"):format(i, tostring(v.name), tag[N.GuessSex(v.name)] or "")) end
		if N.Voices()[1] then ns.Print("Pick with /rob voice narrator <n>, male <n>, female <n>.") end
		if not N.Voices()[1] then ns.Print("The client lists no text-to-speech voices. On Windows, add a voice in Settings > Time & language > Speech.") end
	elseif (word == "voice" or word == "narrator") and n then c.voice = n
	elseif word == "male" and n then c.male = n > 0 and n or nil
	elseif word == "female" and n then c.female = n > 0 and n or nil
	elseif r == "acted on" or r == "acted off" then c.acted = (r == "acted on")
	elseif (word == "speed" or word == "rate") and n then c.rate = math.max(-10, math.min(10, n))
	elseif word == "volume" and n then c.volume = math.max(0, math.min(100, n))
	elseif r == "read accept" or r == "read open" or r == "read detail" then c.read = (r == "read accept") and "accept" or "detail"
	elseif r == "chain on" or r == "chain off" then c.chain = (r == "chain on")
	elseif r == "lore on" or r == "lore off" then c.lore = (r == "lore on")
	elseif r == "done on" or r == "done off" then c.progress = (r == "done on")
	elseif r ~= "" then ns.Print("Usage: /rob voice on|off|test|stop|voices|narrator <n>|male <n>|female <n>|acted on|off|speed <-10..10>|volume <0..100>|read open|read accept|chain on|off|lore on|off|done on|off")
	end
	ns.Print(N.Status())
end

-- /rob story [questID]: what this quest is about and how you got here (from your quest journal)
local function Story(rest)
	local id = tonumber(rest:match("%d+") or "")
	local lines, qid = ns.Narrator.StoryLines(id)
	if not lines then ns.Print("No quest to tell yet: accept one, or give its ID (/rob story 1234).") return end
	for _, l in ipairs(lines) do ns.Print(l) end
	if ns.db.voice.on then ns.Narrator.Say(lines, true) end
	ns.Log("story", "asked for the story of quest " .. tostring(qid))
end

local function OnOff(v) return v == "on" or v == "1" or v == "true" end

local function Way(rest)
	-- "/rob way 45.2 60.1 Some title" or "/rob way Westfall 45.2 60.1 Title"
	local zone, x, y, title = rest:match("^(.-)%s*([%d%.]+)[%s,]+([%d%.]+)%s*(.*)$")
	if not x then ns.Print("Usage: /rob way [zone] x y [title]") return end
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


-- Quest cleanup: drop every quest the plan doesn't use. Completed quests stay (free XP).
-- Preview with /rob cleanup, then /rob cleanup yes to abandon. Runs only when you type it.
local function PlanQuestIDs()
	local keep = {}
	local notes = ns.Plan
	for _, w in ipairs(notes and notes.waypoints or {}) do
		if w.done then keep[w.done] = true end
		if w.turnin then keep[w.turnin] = true end
	end
	for id in pairs(notes and notes.keepQuests or {}) do keep[id] = true end
	return keep
end

local function CleanupList()
	local keep, drop = PlanQuestIDs(), {}
	for _, q in ipairs(ns.State.Quests()) do
		if not keep[q.id] and not q.complete then drop[#drop + 1] = q end
	end
	return drop
end

local function AbandonOne(q)
	if not C_QuestLog.GetLogIndexForQuestID(q.id) then return false end
	C_QuestLog.SetSelectedQuest(q.id)
	C_QuestLog.SetAbandonQuest()
	C_QuestLog.AbandonQuest()
	return true
end

local function Cleanup(rest)
	local drop = CleanupList()
	if #drop == 0 then ns.Print("Quest log is clean - nothing off-plan to drop.") return end
	if rest ~= "yes" then
		ns.Print(("|cffffd100%d quest(s) not on your speed plan|r (completed quests are kept):"):format(#drop))
		for _, q in ipairs(drop) do ns.Print(("  - %s (%d)"):format(q.title or "?", q.id)) end
		ns.Print("Type |cffffff00/rob cleanup yes|r to abandon them.")
		return
	end
	local i = 0
	local function Next()
		i = i + 1
		local q = drop[i]
		if not q then
			ns.Print(("Abandoned %d quest(s)."):format(#drop))
			if ns.Guide then ns.Guide:Recompute() end
			return
		end
		if AbandonOne(q) then ns.Print("Abandoned: " .. (q.title or q.id))
		else ns.Print("Couldn't abandon: " .. (q.title or q.id)) end
		C_Timer.After(0.4, function() ns.Safe("cleanup", Next) end)
	end
	Next()
end

local function Quests()
	local list = ns.Automation.QuestXP()
	if #list == 0 then ns.Print("Quest log is empty.") return end
	ns.Print("|cffffd100Your quests by XP|r (from the game):")
	for _, q in ipairs(list) do
		ns.Print(("  %s%s|r %s XP%s"):format(q.complete and "|cff00ff00" or "", q.title or q.id, q.xp > 0 and q.xp or "?", q.complete and " - ready to turn in" or ""))
	end
end

local function Toggle(key, label, rest)
	if rest == "on" or rest == "off" then ns.db[key] = rest == "on" end
	ns.Print(("%s: %s"):format(label, ns.db[key] and "|cff00ff00on|r" or "|cffff4040off|r"))
end

local function Auto(rest)
	if rest == "on" or rest == "off" then
		for _, k in ipairs({ "autoQuest", "autoSell", "autoRepair", "autoRanks" }) do ns.db[k] = rest == "on" end
	end
	ns.Print(("Auto - quest turn-in %s (accept: " .. (ns.db.autoAccept and "auto" or "you") .. "), sell %s, repair %s, spell ranks %s. Hold Shift at an NPC to do it by hand."):format(
		ns.db.autoQuest and "on" or "off", ns.db.autoSell and "on" or "off", ns.db.autoRepair and "on" or "off", ns.db.autoRanks and "on" or "off"))
end

local function RanksCmd(rest)
	if rest == "on" or rest == "off" then return Toggle("autoRanks", "Auto spell-rank upgrades", rest) end
	ns.Ranks.Run(true)
end

-- Minimap addon-menu button (TOC AddonCompartmentFunc)
function RidersOfBrohan_OnAddonCompartmentClick()
	ns.Safe("compartment", function() ns.Guide:Recompute() ns.Guide:Announce(true) end)
end

local function Sync(msg)
	ns.Safe("selftest", ns.SelfTest.Run)
	ns.State.Snapshot()
	ns.Print(msg or "Saving your state for your AI assistant and reloading...")
	C_UI.Reload()
end

-- Questing mode: off = no arrow, no guidance chat. On = sync, then find your place in the plan.
local function Questing(rest)
	if rest == "off" then
		ns.char.questing = false
		ns.Guide:Recompute()
		ns.Arrow.ApplySettings()
		ns.Print("Questing mode |cffff4040off|r - arrow hidden. |cffffff00/rob questing on|r to resume (it syncs and finds your place).")
	elseif rest == "on" then
		ns.char.questing = true
		ns.char.questingResync = true
		ns.char.planRequest = nil -- the companion re-plans on its own if the plan is finished
		Sync("Questing mode |cff00ff00on|r - syncing so your plan picks up where you are...")
	else
		ns.Print(("Questing mode is %s. |cffffff00/rob questing on|off|r"):format(ns.char.questing ~= false and "|cff00ff00on|r" or "|cffff4040off|r"))
	end
end

-- Ask the companion app (outside the game) for a fresh plan.
local function PlanRequest()
	ns.char.planRequest = time()
	ns.char.planRequestSeen = nil
	Sync("Asking your companion for a new plan - syncing...")
end

-- Ask your AI anything: the question rides along with the sync; the companion answers in chat
-- after the next /reload (and can propose a plan, bars or UI changes you then apply yourself).
local function Ask(text)
	text = strtrim(text or "")
	if text == "" then ns.Print("Usage: /rob ask <question>  e.g. /rob ask what should I do with my Wool Cloth?") return end
	ns.char.aiAsk = { at = time(), text = text:sub(1, 300) }
	ns.char.aiAskSeen = nil
	Sync("Asking your AI - syncing...")
end
ns.Ask = Ask

-- Companion status after login/reload (it writes Data/Companion.lua)
local function CompanionReport()
	local c = ns.Companion or {}
	local alive = c.heartbeat and (time() - c.heartbeat) < 180
	local ask = ns.char.aiAsk
	if ask and not ns.char.aiAskSeen and c.kind == "answer" and c.request and c.request >= ask.at - 5 then
		ns.char.aiAskSeen = true
		if c.state == "ready" then
			ns.Print("|cff4fc3f7AI:|r " .. tostring(c.message or ""))
			ns.Narrator.Answer(c.message)
		else ns.Print("|cffff4040AI couldn't answer:|r " .. tostring(c.message or "?")) end
		return
	elseif ask and not ns.char.aiAskSeen and ask.at > time() - 600 then
		if alive then ns.Print("Your AI is thinking about: |cffffffff" .. ask.text .. "|r (you'll get a Windows notification - then |cffffff00/reload|r).")
		else ns.Print("|cffff4040Companion app isn't running|r, so nobody got your question. Start it on your PC (Start Companion).") end
	end
	local req = ns.char.planRequest
	if c.state == "error" and c.at and (not req or c.at >= req - 5) then
		ns.Print("|cffff4040Companion couldn't make a plan:|r " .. tostring(c.message or "?"))
	elseif req and not ns.char.planRequestSeen then
		if c.state == "ready" and c.request and c.request >= req - 5 then
			ns.char.planRequestSeen = true
			ns.Print("|cff00ff00New plan loaded.|r " .. (c.message or ""))
		elseif c.state == "working" or alive then
			ns.Print("Your companion is writing your plan (1-3 min). You'll get a Windows notification - then |cffffff00/reload|r.")
		else
			ns.Print("|cffff4040Companion app isn't running.|r Start it on your PC (Start Companion), or ask your AI to |cffffff00plan my session|r.")
		end
	end
end

-- After a questing-on resync: say where you are in the plan, or that it needs a new one.
ns:On("CG_READY", function()
	C_Timer.After(5, function() ns.Safe("companion", CompanionReport) end)
	if not ns.char.questingResync then return end
	ns.char.questingResync = nil
	C_Timer.After(4, function()
		ns.Safe("questing resume", function()
			local st = ns.Guide:PlanStatus()
			if st.status == "active" then
				ns.Print(("Back on your plan: step %d/%d - %s"):format(st.step, st.total, st.title or "?"))
				ns.Guide:Recompute()
				ns.Guide:Announce(true)
			elseif st.status == "none" then
				ns.Print("No plan loaded. Ask your AI assistant to |cffffff00plan my session|r (your state is synced), then |cffffff00/reload|r.")
			else
				ns.Print(ns.Guide.NeedNewPlanText(st))
			end
		end)
	end)
end)

-- /rob perf [on|off|reset]: the profiler in Core.lua (ns.Perf). Session only: /reload turns it off.
local PERF_ROWS = 10
local function Perf(rest)
	local P = ns.Perf
	if rest == "on" then
		if P.Set(true) then ns.Print("Profiler on. Play a while, then |cffffff00/rob perf|r. |cffffff00/rob perf off|r when done.")
		else ns.Print("Profiler unavailable: this client has no debugprofilestop.") end
		return
	elseif rest == "off" then P.Set(false) ns.Print("Profiler off (no cost now). Its numbers stay until |cffffff00/rob perf reset|r.") return
	elseif rest == "reset" then P.Reset() ns.Print("Profiler numbers cleared.") return
	elseif rest ~= "" then ns.Print("Usage: /rob perf on|off|reset, or /rob perf for the report") return end
	local rows, mods = P.Rows()
	local QD = ns.QuestData
	if QD and QD.loadMs then ns.Print(("Quest data addon loaded in %.0f ms at login."):format(QD.loadMs)) end
	if #rows == 0 then
		ns.Print(P.on and "Profiler on, nothing measured yet." or "Profiler off. |cffffff00/rob perf on|r to measure the addon's own work.")
		return
	end
	ns.Print("Profiler " .. P.Summary() .. " (times include nested calls)")
	ns.Print("By module:")
	for i, m in ipairs(mods) do
		if i > PERF_ROWS then break end
		ns.Print(("  %-14s %8.1f ms  %6d calls"):format(m.key, m.ms, m.n))
	end
	ns.Print("Busiest handlers (total / calls / avg / max):")
	for i, r in ipairs(rows) do
		if i > PERF_ROWS then break end
		ns.Print(("  %s: %.1f ms / %d / %.2f / %.1f"):format(r.key, r.ms, r.n, r.avg, r.max))
	end
end

local Handle

SLASH_RIDERSOFBROHAN1, SLASH_RIDERSOFBROHAN2 = "/rob", "/brohan"
SlashCmdList.RIDERSOFBROHAN = function(msg) ns.Safe("/rob " .. tostring(msg), Handle, msg) end

Handle = function(msg)
	msg = strtrim(msg or "")
	local cmd, rest = msg:match("^(%S*)%s*(.-)$")
	cmd = (cmd or ""):lower()
	local db, char = ns.db, ns.char

	if cmd == "" then Start()
	elseif cmd == "help" then Help()
	elseif cmd == "next" then ns.Guide:Recompute() ns.Guide:Announce(true)
	elseif cmd == "skip" then ns.Guide:Skip()
	elseif cmd == "wrong" then ns.WrongSpots.Command(rest)
	elseif cmd == "level" then char.mode = "level" ns.Print("Leveling mode.") ns.Guide:Recompute()
	elseif cmd == "herb" or cmd == "mine" then
		char.mode, char.gather = "gather", cmd
		ns.Print(cmd == "herb" and "Herbalism mode - I'll lead you to herbs." or "Mining mode - I'll lead you to ore.")
		ns.Guide:Recompute()
	elseif cmd == "way" then Way(rest)
	elseif cmd == "clear" then ns.Guide:ClearManual()
	elseif cmd == "quests" then Quests()
	elseif cmd == "ranks" then RanksCmd(rest:lower())
	elseif cmd == "auto" then Auto(rest:lower())
	elseif cmd == "autoquest" then Toggle("autoQuest", "Auto quest turn-in", rest:lower())
	elseif cmd == "autoaccept" then Toggle("autoAccept", "Auto quest accept", rest:lower())
	elseif cmd == "autosell" then Toggle("autoSell", "Auto sell greys + plan 'vendor' items", rest:lower())
	elseif cmd == "panel" then
		local cfg = db.panel
		local r = rest:lower()
		if r == "chat on" or r == "chat off" then cfg.chatToo = (r == "chat on")
		elseif r == "reset" then cfg.point, cfg.x, cfg.y, cfg.closed, cfg.shown = "RIGHT", -30, 120, {}, true ns.Print("Companion window reset; /reload puts it back on the right.")
		elseif r == "on" or r == "off" then ns.Panel.Set(r == "on")
		else ns.Panel.Set(not cfg.shown) end
		ns.Panel.Render()
		ns.Print("Companion window: " .. (cfg.shown and "|cff00ff00shown|r (drag the title to move it; click a section title to fold it)" or "hidden, guide lines go to chat")
			.. (cfg.chatToo and "; lines also in chat" or ""))
	elseif cmd == "voice" then Voice(rest)
	elseif cmd == "story" then Story(rest)
	elseif cmd == "tracker" then
		if rest == "on" or rest == "off" then ns.Tracker.Set(rest == "on") end
		ns.Print("Quest tracker: " .. (db.trackerOn and "|cff00ff00ours|r (Shift-drag to move)" or "Blizzard's"))
	elseif cmd == "pins" then Toggle("pins", "Map pins", rest:lower()) if ns.Pins then ns.Pins.Refresh() end
	elseif cmd == "autorepair" then Toggle("autoRepair", "Auto repair", rest:lower())
	elseif cmd == "clash" then ns.Clash.Report(true)
	elseif cmd == "busy" then Toggle("crowdNudge", "Busy camp reminder", rest:lower())
	elseif cmd == "cleanup" then Cleanup(rest:lower())
	elseif cmd == "route" then Route()
	elseif cmd == "dungeons" then Dungeons()
	elseif cmd == "camp" or cmd == "camping" then ns.Camp.Report()
	elseif cmd == "prof" or cmd == "profs" or cmd == "professions" then ns.Professions.Report()
	elseif cmd == "class" then ns.ClassCoach.Report()
	elseif cmd == "train" or cmd == "training" or cmd == "trainer" then ns.Trainer.Report()
	elseif cmd == "party" or cmd == "group" then ns.Party.Report()
	elseif cmd == "completionist" then Toggle("completionist", "Completionist (do every at-level quest in your area)", rest:lower())
	elseif cmd == "ah" then ns.Auction.Report()
	elseif cmd == "selftest" or cmd == "test" then ns.SelfTest.Print()
	elseif cmd == "perf" then Perf(rest:lower())
	elseif cmd == "sync" then Sync()
	elseif cmd == "questing" then Questing(rest:lower())
	elseif cmd == "plan" then PlanRequest()
	elseif cmd == "ask" then Ask(rest)
	elseif cmd == "map" then ns.Focus.Command(rest)
	elseif cmd == "extras" then ns.Focus.ExtrasCommand(rest)
	elseif cmd == "recipes" then ns.QuestData.Recipes(rest)
	elseif cmd == "log" then ns.Logistics.LogReport()
	elseif cmd == "flights" or cmd == "fp" then
		if rest == "on" or rest == "off" then ns.db.flightNudge = (rest == "on") ns.Print("Flight path reminders " .. rest .. ".")
		else ns.Logistics.FlightsReport() end
	elseif cmd == "travel" then
		if rest == "on" or rest == "off" then ns.db.travelNudge = (rest == "on") ns.Print("Travel tips for far targets " .. rest .. ".")
		else ns.Logistics.TravelReport() end
	elseif cmd == "find" then if rest == "" then ns.Print("Usage: /rob find herbalism trainer | flight master | innkeeper | ...") else ns.QuestData.Find(rest) end
	elseif cmd == "bars" then ns.Bars.Apply(rest:lower() == "yes")
	elseif cmd == "status" then
		local s = ns.State.Snapshot()
		ns.Print(("Mode %s. Questie %s. Auctionator %s. Goal: %s"):format(char.mode, s.questie and "ready" or "not ready",
			ns.Auction and _G.Auctionator and "yes" or "no", ns.Guide.current and ns.Guide.current.title or "none"))
	elseif cmd == "arrow" then
		local sub, arg = rest:match("^(%S*)%s*(.-)$")
		if sub == "lock" then db.arrow.locked = true
		elseif sub == "unlock" then db.arrow.locked = false ns.Print("Shift-drag the arrow to move it.")
		elseif sub == "reset" then local d = ns.defaults.arrow db.arrow.point, db.arrow.x, db.arrow.y, db.arrow.scale = d.point, d.x, d.y, d.scale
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
