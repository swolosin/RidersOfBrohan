-- RidersOfBrohan: quest narration and the quest journal.
--   Journal: every quest you open, accept and hand in is kept (title, quest text, objective, the
--            NPC, zone, your level, when). /rob sync saves it, so your AI can answer "why am I on
--            this chain, how did we get here" (MCP tool quest_story), and /rob story shows it here.
--   Voice:   reads the quest aloud with the game's own text-to-speech (C_VoiceChat.SpeakText, the
--            voices Windows or macOS gives the client). When you open a quest: its title and text.
--            When you accept and walk off: your task, where it sits in its chain ("part 3 of 5,
--            before this you did ..."), and who takes it back. When the objectives are done: where
--            to hand it in. The first time you enter a zone or town: its lore (Data/Lore.lua). A quest
--            in your AI's plan can bring its own lore (ns.Plan.lore), and the AI's answer to /rob ask
--            is read after the /reload. Off by default: /rob voice on. Reads nothing you didn't open; never
--            presses anything.
-- Who speaks: the quest giver's own words (quest text, progress and completion text) in a voice that
-- matches the NPC (male or female, from UnitSex at the quest window), and everything else (title,
-- your task, the chain, where to hand it in) in the narrator voice the player picks. The game's
-- voices can't emote, so "acted" here means the right voice per speaker; acted performances are
-- SpeakStone's AI voice packs, which we leave the quest text to when it's loaded.
-- If another narration addon is loaded (Forever TTS / VoiceOver, SpeakStone) it reads the quest
-- text and we only add the chain lines, so you don't hear it twice. Their folder names here are
-- UNCONFIRMED (docs/research/2026-12-12_quest_narration.md).
local _, ns = ...
local N = {}
ns.Narrator = N

N.JOURNAL_MAX = 400       -- quests kept per character
N.TEXT_MAX = 1200         -- characters of quest text kept per quest
N.JOURNAL_FULL = 150      -- newest quests that keep their full text; older handed-in ones keep OLD_TEXT
N.OLD_TEXT = 300          -- (a story's earlier steps only quote a sentence or two; SavedVariables stay small)
N.CHUNK = 260             -- longest piece handed to the voice at once
N.OTHER_VOICE_ADDONS = { "VoiceOver", "AI_VoiceOver", "ForeverTTS", "Forever_TTS", "ForeverTTSVoice", "SpeakStone", "SpeakStoneForever" }

-- Pure helpers (tested in tests/run_tests.py) --------------------------------------------------

-- Game text to plain speech: no colour codes, no line breaks, single spaces.
function N.Clean(s)
	if type(s) ~= "string" then return "" end
	s = s:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|n", " "):gsub("|T.-|t", "")
	s = s:gsub("[\r\n]+", " "):gsub("%s+", " ")
	return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

-- Split text into pieces of at most max characters, at sentence ends where possible.
function N.Pieces(s, max)
	max = max or N.CHUNK
	s = N.Clean(s)
	local sentences, pos = {}, 1
	while pos <= #s do
		local a, b = s:find("[%.%!%?]+[\"']?%s", pos)
		if not a then sentences[#sentences + 1] = s:sub(pos) break end
		sentences[#sentences + 1] = s:sub(pos, b - 1)
		pos = b + 1
	end
	local out, cur = {}, ""
	local function flush() if cur ~= "" then out[#out + 1] = cur cur = "" end end
	for _, sen in ipairs(sentences) do
		sen = N.Clean(sen)
		while #sen > max do
			flush()
			local at = sen:sub(1, max):match(".*()%s") or max
			if at < 2 then at = max end
			out[#out + 1] = N.Clean(sen:sub(1, at))
			sen = N.Clean(sen:sub(at + 1))
		end
		if sen ~= "" then
			if cur ~= "" and #cur + 1 + #sen > max then flush() end
			cur = cur == "" and sen or (cur .. " " .. sen)
		end
	end
	flush()
	return out
end

-- Voices by name -> sex (2 male, 3 female, as UnitSex), so an NPC gets a voice that fits without the
-- player setting anything. The names are the usual Windows (SAPI / OneCore / natural) and macOS voices;
-- what a client lists depends on the computer (UNCONFIRMED per machine; /rob voice male|female <n> sets
-- them by hand).
N.VOICE_SEX = {}
for _, n in ipairs({ "david", "mark", "george", "james", "richard", "ravi", "sean", "guy", "davis", "christopher",
	"eric", "roger", "steffan", "ryan", "william", "liam", "connor", "andrew", "brian", "tony", "jason",
	"stefan", "paul", "pablo", "raul", "alex", "fred", "daniel", "rishi", "tom", "evan", "nathan", "oliver",
	"arthur", "aaron", "gordon", "lee", "reed", "rocko", "eddy", "grandpa", "ralph", "junior", "albert",
	"thomas", "yannick", "jorge", "juan", "luca", "diego", "xander", "otoya", "male" }) do N.VOICE_SEX[n] = 2 end
for _, n in ipairs({ "zira", "hazel", "susan", "catherine", "linda", "heera", "aria", "jenny", "ana", "michelle",
	"sonia", "libby", "natasha", "clara", "emily", "ava", "emma", "jane", "nancy", "sara", "katja", "hedda",
	"hortense", "julie", "helena", "laura", "sabina", "samantha", "victoria", "karen", "moira", "tessa",
	"fiona", "veena", "allison", "joelle", "noelle", "zoe", "kate", "serena", "martha", "nicky", "sandy",
	"shelley", "flo", "grandma", "kathy", "amelie", "anna", "monica", "paulina", "alice", "kyoko", "yuna",
	"female" }) do N.VOICE_SEX[n] = 3 end

-- 2 / 3 / nil for a voice name like "Microsoft Zira Desktop - English (United States)" or "Samantha".
function N.GuessSex(name)
	if type(name) ~= "string" then return nil end
	for w in name:lower():gmatch("%a+") do
		if w ~= "microsoft" and N.VOICE_SEX[w] then return N.VOICE_SEX[w] end
	end
	return nil
end

-- The voiceID for a speaker: sex nil = the narrator; 2 / 3 = a male / female NPC. cfg.voice, cfg.male
-- and cfg.female are indexes into the voice list the player chose; otherwise the first voice whose
-- name fits, preferring one that isn't the narrator's. alt is the game's "alternate" voice, used for
-- an NPC when no voice fits, so the giver at least sounds different from the narrator.
function N.PickVoice(voices, cfg, sex, std, alt)
	local function at(i) return i and voices[i] and voices[i].voiceID end
	local narrator = at(cfg.voice) or std or (voices[1] and voices[1].voiceID) or 0
	if sex ~= 2 and sex ~= 3 then return narrator end
	if cfg.acted == false then return narrator end
	local chosen = at(sex == 2 and cfg.male or cfg.female)
	if chosen then return chosen end
	local fallback
	for _, v in ipairs(voices) do
		if N.GuessSex(v.name) == sex then
			if v.voiceID ~= narrator then return v.voiceID end
			fallback = fallback or v.voiceID
		end
	end
	return fallback or alt or narrator
end

local function FirstSentence(s)
	s = N.Clean(s)
	return s:match("^(.-[%.%!%?])%s") or s
end

-- Keep (or update) one quest in the journal. fields: t title, x text, o objective, p progress text,
-- r reward text, g giver, z zone, lv level, a accepted (time), d done (time). Trims long text and
-- drops the oldest entries past max.
function N.Record(journal, id, fields, now, max)
	if not (journal and id) then return end
	local e = journal[id] or {}
	for k, v in pairs(fields) do
		if type(v) == "string" then
			v = N.Clean(v)
			if #v > N.TEXT_MAX then v = v:sub(1, N.TEXT_MAX) end
			if v ~= "" then e[k] = v end
		elseif v ~= nil then
			e[k] = v
		end
	end
	e.s = now or e.s or 0
	journal[id] = e
	max = max or N.JOURNAL_MAX
	local n, oldest, oldID = 0, nil, nil
	for qid, x in pairs(journal) do
		n = n + 1
		if not oldest or (x.s or 0) < oldest then oldest, oldID = x.s or 0, qid end
	end
	if n > max and oldID ~= id then journal[oldID] = nil end
	return e
end

-- Shorten old entries: past the newest `full` (by last seen), quests already handed in keep `cut`
-- characters of their quest and completion text and drop the progress text. Returns how many
-- entries changed. Run once per login. (tested)
function N.Trim(journal, full, cut)
	if type(journal) ~= "table" then return 0 end
	full, cut = full or N.JOURNAL_FULL, cut or N.OLD_TEXT
	local list = {}
	for id, e in pairs(journal) do if type(e) == "table" then list[#list + 1] = { id = id, s = tonumber(e.s) or 0 } end end
	if #list <= full then return 0 end
	table.sort(list, function(a, b) return a.s > b.s end)
	local changed = 0
	for i = full + 1, #list do
		local e = journal[list[i].id]
		if e.d then
			local before = (e.x and #e.x or 0) + (e.r and #e.r or 0) + (e.p and 1 or 0)
			if e.x and #e.x > cut then e.x = e.x:sub(1, cut) end
			if e.r and #e.r > cut then e.r = e.r:sub(1, cut) end
			e.p = nil
			if (e.x and #e.x or 0) + (e.r and #e.r or 0) ~= before then changed = changed + 1 end
		end
	end
	return changed
end

local function QName(DB, id, journal)
	local q = DB and DB.Quest(id)
	return (journal and journal[id] and journal[id].t) or (q and q.n) or ("quest " .. tostring(id))
end

-- "This is part 3 of 5 in its chain. Before this: A, then B. Next comes C." (nil when it stands alone)
function N.ChainLine(DB, qid, who, completed, journal)
	if not (DB and DB.Chain and DB.Quest(qid)) then return nil end
	local c = DB.Chain(qid, who, completed)
	if c.total <= 1 then return nil end
	local parts = { ("This is part %d of %d in its chain."):format(c.pos, c.total) }
	local b = c.before
	if #b == 1 then
		parts[#parts + 1] = ("Before this you did %s."):format(QName(DB, b[1], journal))
	elseif #b >= 2 then
		parts[#parts + 1] = ("Before this: %s, then %s."):format(QName(DB, b[#b - 1], journal), QName(DB, b[#b], journal))
	end
	if c.after[1] then
		parts[#parts + 1] = (#c.after == 1 and "It ends with %s." or "Next comes %s."):format(QName(DB, c.after[1], journal))
	else
		parts[#parts + 1] = "It's the last part."
	end
	return table.concat(parts, " ")
end

local function EnderName(DB, q)
	local npc = q and q.e and DB.NPC and DB.NPC(q.e)
	return npc and npc.n
end

-- What the voice says when you open a quest: its title (narrator), then its text (the quest giver).
function N.DetailScript(entry)
	local out = {}
	if entry.t then out[1] = entry.t .. "." end
	for _, p in ipairs(N.Pieces(entry.x or "")) do out[#out + 1] = p end
	return out
end

-- The same as speaker parts: { narrator lines }, { giver lines }.
function N.DetailParts(entry)
	return entry.t and { entry.t .. "." } or {}, N.Pieces(entry.x or "")
end

local function SayDetail(entry, replace)
	local title, words = N.DetailParts(entry)
	N.Say(title, replace)
	N.Say(words, false, entry.gs)
end

-- What it says once you accept and walk off: your task, the chain, who takes it back.
function N.AcceptScript(entry, chainLine, ender)
	local out = {}
	local task = entry.o or entry.goal
	if task then for _, p in ipairs(N.Pieces("Your task: " .. task)) do out[#out + 1] = p end end
	if chainLine then out[#out + 1] = chainLine end
	if ender then out[#out + 1] = ("Hand it in to %s."):format(ender) end
	return out
end

-- The story of one quest as lines for chat or the window (and the voice, on /rob story).
function N.Story(DB, qid, who, completed, journal)
	local q = DB and DB.Quest(qid)
	local e = journal and journal[qid] or {}
	if not (q or e.t) then return { ("I have nothing on quest %s yet."):format(tostring(qid)) } end
	local lines = { ("%s%s"):format(QName(DB, qid, journal), q and q.l and (" (level " .. q.l .. ")") or "") }
	local cl = N.ChainLine(DB, qid, who, completed, journal)
	if cl then lines[#lines + 1] = cl end
	local goal = e.o or (q and q.g)
	if goal then lines[#lines + 1] = "Goal: " .. N.Clean(goal) end
	local c = DB and DB.Chain and q and DB.Chain(qid, who, completed)
	if c and #c.before > 0 then
		lines[#lines + 1] = "How you got here:"
		for i = math.max(1, #c.before - 2), #c.before do
			local id = c.before[i]
			local je = journal and journal[id]
			local said = je and je.x and FirstSentence(je.x)
			lines[#lines + 1] = ("- %s%s"):format(QName(DB, id, journal), said and (": " .. said) or "")
		end
	end
	if e.x then lines[#lines + 1] = "The story: " .. FirstSentence(e.x) end
	local ender = EnderName(DB, q)
	if ender then lines[#lines + 1] = ("Hand it in to %s."):format(ender) end
	return lines
end

-- The quest the window's story section is about: the newest quest you accepted and haven't
-- handed in that's still in your log.
function N.Current(journal, inLog)
	local best, bestT
	for id, e in pairs(journal or {}) do
		if e.a and not e.d and (not inLog or inLog[id]) and (not bestT or e.a > bestT) then best, bestT = id, e.a end
	end
	return best
end

-- Game side -------------------------------------------------------------------------------------

local function Cfg() return ns.db.voice end
local function Journal()
	if not ns.char then return nil end
	ns.char.journal = ns.char.journal or {}
	return ns.char.journal
end
local function DB()
	local QD = ns.QuestData
	return QD and QD.Ready() and QD.db and QD.db.DB
end
local function Who() return ns.QuestData and ns.QuestData.Who() end
local function Completed() return ns.QuestData and ns.QuestData.Completed() or {} end
local function Now() return (time and time()) or 0 end

local function AddonLoaded(name)
	local ok, loaded = pcall(C_AddOns.IsAddOnLoaded, name)
	return ok and loaded and true or false
end

function N.OtherVoice()
	for _, name in ipairs(N.OTHER_VOICE_ADDONS) do if AddonLoaded(name) then return name end end
	return nil
end

-- Text to speech state (see N.SpeakNow for the call itself).
N.api = nil       -- "plain" once a line was spoken, nil before that or with no TTS
N.apiError = nil

function N.Voices()
	if not (C_VoiceChat and C_VoiceChat.GetTtsVoices) then return {} end
	local ok, list = pcall(C_VoiceChat.GetTtsVoices)
	return (ok and type(list) == "table") and list or {}
end

-- The game's own two voice choices (Options > Accessibility > Text to Speech): standard and alternate.
local function GameVoice(kind)
	if not (C_TTSSettings and C_TTSSettings.GetVoiceOptionID and Enum and Enum.TtsVoiceType) then return nil end
	local ok, id = pcall(C_TTSSettings.GetVoiceOptionID, Enum.TtsVoiceType[kind])
	return ok and id or nil
end

local function VoiceID(sex)
	return N.PickVoice(N.Voices(), Cfg(), sex, GameVoice("Standard"), GameVoice("Alternate"))
end

-- 2 male, 3 female, nil unknown: the NPC whose quest window is open (the giver, or the one you hand in to).
function N.NpcSex()
	if not (UnitExists and UnitSex and UnitExists("npc")) then return nil end
	local ok, sex = pcall(UnitSex, "npc")
	return ok and (sex == 2 or sex == 3) and sex or nil
end

-- Forever's signature (VoiceChatDocumentation.lua, forever branch):
--   C_VoiceChat.SpeakText(voiceID, text, rate, volume, overlap)
-- Retail's older form took a destination after the text; Forever has no
-- Enum.VoiceTtsDestination, so there is only this one form.
function N.SpeakNow(text, sex)
	if not (C_VoiceChat and C_VoiceChat.SpeakText) then N.apiError = "C_VoiceChat.SpeakText missing" return false end
	local c = Cfg()
	local ok, err = pcall(C_VoiceChat.SpeakText, VoiceID(sex), text, c.rate or 0, c.volume or 100, false)
	if ok then
		N.api, N.apiError = "plain", nil
		N.awaitStart, N.utterance = true, nil -- our line's STARTED names its utterance
	else N.apiError = tostring(err) end
	return ok
end

-- Which PLAYBACK_FINISHED is ours. After a Stop, the interrupted line's FINISHED can arrive after the
-- next line started and would skip it. On Forever STARTED, FINISHED and FAILED carry the utteranceID
-- first (Blizzard's API docs, build 71346): a FINISHED that comes before our line's STARTED, or names
-- another utterance, isn't ours. Until a STARTED was seen: the first FINISHED within N.STOP_GRACE
-- seconds of stopping a line that was playing is ignored instead.
N.STOP_GRACE = 0.3
function N.FinishedIsOurs(utteranceID, now)
	local stale = N.staleAt
	N.staleAt = nil
	if N.sawStarted then
		return not N.awaitStart and (utteranceID == nil or N.utterance == nil or utteranceID == N.utterance)
	end
	return not (stale and now and now - stale < N.STOP_GRACE)
end

function N.Stop()
	-- a line was playing: its FINISHED may still come (see N.FinishedIsOurs)
	N.staleAt = N.speaking and GetTime and GetTime() or nil
	N.queue, N.seq, N.speaking = {}, (N.seq or 0) + 1, false
	if C_VoiceChat and C_VoiceChat.StopSpeakingText then pcall(C_VoiceChat.StopSpeakingText) end
end

-- Queue: the next line starts when the client says the last one finished; a timer covers clients
-- that don't send that event (about 2.6 words a second at normal speed, plus slack).
N.queue, N.seq = {}, 0
local function Seconds(text, rate)
	local words = select(2, text:gsub("%S+", "")) or 1
	local speed = 1 + (rate or 0) * 0.08
	return words / (2.6 * math.max(speed, 0.3))
end

local function Next()
	local line = table.remove(N.queue, 1)
	if not line then N.speaking = false return end
	local text, sex = line, nil
	if type(line) == "table" then text, sex = line.text, line.sex end
	N.seq = N.seq + 1
	local mine = N.seq
	if not N.SpeakNow(text, sex) then N.queue, N.speaking = {}, false return end
	local wait = Seconds(text, Cfg().rate) * (N.sawFinished and 3 or 1.4) + (N.sawFinished and 5 or 2)
	if C_Timer then C_Timer.After(wait, function() if N.seq == mine then ns.Safe("narrator", Next) end end) end
end

-- Speak lines now (replace = drop what was queued) or after what's playing. sex: nil = narrator,
-- 2 / 3 = in the voice of a male / female NPC.
function N.Say(lines, replace, sex)
	if not (Cfg().on and lines and lines[1]) then return end
	local idle = #N.queue == 0 and not N.speaking
	if replace then N.Stop() idle = true end
	for _, l in ipairs(lines) do N.queue[#N.queue + 1] = sex and { text = l, sex = sex } or l end
	if idle then N.speaking = true Next() end
end

ns:On("VOICE_CHAT_TTS_PLAYBACK_STARTED", function(_, utteranceID)
	N.sawStarted = true
	if N.awaitStart then N.awaitStart, N.utterance = false, utteranceID end
end)

ns:On("VOICE_CHAT_TTS_PLAYBACK_FINISHED", function(_, utteranceID)
	N.sawFinished = true
	if not N.FinishedIsOurs(utteranceID, GetTime and GetTime()) then return end
	if #N.queue > 0 then Next() else N.speaking = false end
end)

-- The client couldn't say our line (it may never have started): go on with the next one.
ns:On("VOICE_CHAT_TTS_PLAYBACK_FAILED", function(_, utteranceID, status)
	N.apiError = "playback failed (" .. tostring(status) .. ")"
	if not N.speaking or (N.utterance ~= nil and utteranceID ~= N.utterance) then return end
	N.awaitStart = false
	if #N.queue > 0 then Next() else N.speaking = false end
end)

-- Events: build the journal, speak -------------------------------------------------------------
local detail = nil  -- the quest window that's open: { id=, entry= }

local function Zone() return GetZoneText and GetZoneText() or nil end
local function NpcName() return UnitName and UnitName("npc") or nil end
local function Level() return UnitLevel and UnitLevel("player") or nil end

ns:On("QUEST_DETAIL", function()
	local id = GetQuestID and GetQuestID()
	if not id or id == 0 then return end
	local entry = N.Record(Journal(), id, {
		t = GetTitleText and GetTitleText(), x = GetQuestText and GetQuestText(),
		o = GetObjectiveText and GetObjectiveText(), g = NpcName(), z = Zone(), lv = Level(), gs = N.NpcSex(),
	}, Now())
	detail = { id = id, entry = entry }
	local c = Cfg()
	if c.on and c.read ~= "accept" and not N.OtherVoice() then SayDetail(entry or {}, true) end
end)

ns:On("QUEST_ACCEPTED", function(_, id)
	if not id or id == 0 then return end
	local je = Journal()
	local entry = N.Record(je, id, { a = Now() }, Now())
	if not entry then return end
	if not entry.t and C_QuestLog and C_QuestLog.GetTitleForQuestID then entry.t = C_QuestLog.GetTitleForQuestID(id) end
	local wasOpen = detail and detail.id == id
	detail = nil
	local c = Cfg()
	if not c.on then return end
	local db = DB()
	local q = db and db.Quest(id)
	if not entry.o and q then entry.goal = q.g end
	local readText = c.read == "accept" and not N.OtherVoice()
	local lines = N.PlanLore(id)
	for _, l in ipairs(N.AcceptScript(entry, c.chain ~= false and N.ChainLine(db, id, Who(), Completed(), je) or nil, EnderName(db, q))) do
		lines[#lines + 1] = l
	end
	entry.goal = nil
	local function speak()
		if readText then SayDetail(entry) end
		N.Say(lines)
	end
	-- after the quest text (if it's still being read), as you walk away
	if wasOpen and C_Timer then C_Timer.After(1.5, ns.Guard("narrator", speak)) else speak() end
end)

-- Closed the quest window without accepting: stop reading it. QUEST_ACCEPTED can come well after the
-- window closes on a slow connection, so wait a little and check the log too before cutting the reading.
N.CLOSE_WAIT = 1.5
ns:On("QUEST_FINISHED", function()
	local open = detail
	if not open or not C_Timer then return end
	C_Timer.After(N.CLOSE_WAIT, ns.Guard("narrator", function()
		if detail ~= open then return end
		detail = nil
		local inLog = C_QuestLog and C_QuestLog.GetLogIndexForQuestID and C_QuestLog.GetLogIndexForQuestID(open.id)
		if not inLog and Cfg().on then N.Stop() end
	end))
end)

ns:On("QUEST_PROGRESS", function()
	local id = GetQuestID and GetQuestID()
	if id and id ~= 0 then N.Record(Journal(), id, { p = GetProgressText and GetProgressText() }, Now()) end
end)

ns:On("QUEST_COMPLETE", function()
	local id = GetQuestID and GetQuestID()
	if not id or id == 0 then return end
	local entry = N.Record(Journal(), id, { r = GetRewardText and GetRewardText(), es = N.NpcSex() }, Now())
	local c = Cfg()
	if c.on and c.turnin ~= false and entry and entry.r and not N.OtherVoice() then N.Say(N.Pieces(entry.r), true, entry.es) end
end)

ns:On("QUEST_TURNED_IN", function(_, id)
	if id then N.Record(Journal(), id, { d = Now() }, Now()) end
end)

-- Objectives done: say where to hand it in (once per quest).
local wasDone = nil
local function CheckDone()
	local now = {}
	for _, q in ipairs(ns.State and ns.State.Quests() or {}) do
		if q.id then now[q.id] = (q.complete or q.done) and true or false end
	end
	if wasDone and Cfg().on and Cfg().progress ~= false then
		local db = DB()
		for id, done in pairs(now) do
			if done and wasDone[id] == false then
				local q = db and db.Quest(id)
				local ender = EnderName(db, q)
				local name = QName(db, id, Journal())
				N.Say({ ender and ("%s is done. Take it back to %s."):format(name, ender) or ("%s is done. Time to hand it in."):format(name) })
			end
		end
	end
	wasDone = now
end
local pending = false
ns:On("QUEST_LOG_UPDATE", function()
	if pending or not C_Timer then return end
	pending = true
	C_Timer.After(1, function() pending = false ns.Safe("narrator", CheckDone) end)
end)
ns:On("CG_INIT", function() N.Trim(ns.char.journal) end)
ns:On("CG_READY", function()
	if C_Timer then C_Timer.After(4, function() ns.Safe("narrator", CheckDone) end) end
end)

-- Lore --------------------------------------------------------------------------------------------
-- What the AI's plan says about a quest, ready to speak ({} when nothing, or lore is off)
function N.PlanLore(id)
	local text = Cfg().lore ~= false and ns.Plan and ns.Plan.lore and ns.Plan.lore[id]
	return text and N.Pieces(text) or {}
end

-- Pure (tested): the lore to tell where you stand, once per place: key, text. A town's line first.
function N.LoreDue(zone, subzone, heard)
	local text, where = ns.LoreFor(zone, subzone)
	if text and heard[where] then text, where = ns.LoreFor(zone, nil) end
	if text and not heard[where] then return where, text end
end

local function TellLore()
	if not (ns.char and ns.Active() and Cfg().on and Cfg().lore ~= false) then return end
	if InCombatLockdown() or (UnitOnTaxi and UnitOnTaxi("player")) then return end -- told on the next zone event
	ns.char.loreHeard = ns.char.loreHeard or {}
	local where, text = N.LoreDue(ns.Map.CurrentZone(), GetSubZoneText and GetSubZoneText(), ns.char.loreHeard)
	if not where then return end
	ns.char.loreHeard[where] = true
	local lines = N.Pieces(text)
	table.insert(lines, 1, where .. ".")
	N.Say(lines) -- after whatever is being read
end

local loreSoon = false
function N.LoreSoon()
	if loreSoon or not C_Timer or not Cfg().on then return end
	loreSoon = true
	C_Timer.After(3, function() loreSoon = false ns.Safe("narrator", TellLore) end)
end
for _, e in ipairs({ "ZONE_CHANGED", "ZONE_CHANGED_INDOORS", "ZONE_CHANGED_NEW_AREA", "PLAYER_REGEN_ENABLED", "CG_READY" }) do
	ns:On(e, N.LoreSoon)
end

-- The AI's answer to /rob ask (Commands.lua prints it after the /reload)
function N.Answer(text)
	if Cfg().on then N.Say(N.Pieces("Your AI says: " .. tostring(text or ""))) end
end

-- For the companion window and /rob story ------------------------------------------------------
function N.StoryLines(id)
	local db = DB()
	id = id or N.Current(Journal(), ns.QuestData and ns.QuestData.InLog())
	if not id then return nil end
	local lines = N.Story(db, id, Who(), Completed(), Journal())
	for i, l in ipairs(N.PlanLore(id)) do table.insert(lines, 1 + i, l) end
	return lines, id
end

function N.PanelStory()
	local lines = N.StoryLines()
	if not lines then return nil end
	local out = {}
	for i, l in ipairs(lines) do if i <= 6 then out[#out + 1] = l end end
	return out
end

-- The voice list's name for a voiceID ("default" when the client gave none).
local function NameOf(voices, id)
	for _, v in ipairs(voices) do if v.voiceID == id then return v.name end end
	return "default"
end

function N.Status()
	local c = Cfg()
	local api = (C_VoiceChat and C_VoiceChat.SpeakText) and (N.api or "untested") or "none"
	local voices = N.Voices()
	local who = c.acted == false and "quest givers in the narrator's voice"
		or ("quest givers: men %s, women %s"):format(NameOf(voices, VoiceID(2)), NameOf(voices, VoiceID(3)))
	return ("Voice %s. TTS: %s. Narrator %s, %s (%d voices), speed %s, volume %s, reads on %s.%s"):format(
		c.on and "on" or "off", api, NameOf(voices, VoiceID()), who, #voices, tostring(c.rate or 0), tostring(c.volume or 100),
		c.read == "accept" and "accept" or "opening the quest",
		N.OtherVoice() and (" " .. N.OtherVoice() .. " is loaded, so it reads the quest text and I add the chain.") or "")
end
