-- /rob wrong: the player says the spot the arrow points at is wrong (the quest giver isn't there,
-- the camp is empty, the item doesn't drop there). Guide and Questie data for Forever is sometimes
-- off, and the player standing there is the best source we have.
--   /rob wrong [note]  record the current target and leave it out of future picks, so the arrow
--                      moves to the next candidate (another camp, another spawn of the NPC)
--   /rob wrong undo    take the last report back
--   /rob wrong list    show the reports
--   /rob wrong clear   forget them all
--
-- Reports are account-wide (RidersOfBrohanDB.wrongSpots), not per character: a quest giver who
-- isn't where the data says is missing for every character of that faction, an alt shouldn't walk
-- into the same empty camp, and a maintainer turning reports into data fixes (docs/DATA_SOURCES.md,
-- tools/wrong_spots_report.py) collects one list per account. No character name is stored.
--
-- One report:
--   { questID, key, kind = "giver" | "turnin" | "objective" | "plan", mapID, zone, x, y (map percent),
--     mapW, mapH (the map's size in yards, so the 40-yard test works without a zone-size table),
--     npcID, what (mob / NPC / object name from our data), note, time, version,
--     distance (yards from the player to the spot when reported), level, faction }
--
-- The top half is pure (tests, and the MCP server loads this file to give the AI the same answers).
local _, ns = ...
local W = {}
ns.WrongSpots = W

W.YARDS = 40   -- a report covers the same quest + kind within this many yards
-- Map percent taken as 40 yards when a report has no map size (reports from before mapW/mapH, or a
-- map the client couldn't measure). UNCONFIRMED: about right for a 3300-yard zone; zones run ~2000-5000.
W.FALLBACK_PCT = 1.2
W.MAX = 200    -- oldest reports drop off past this
W.NOTE_MAX = 80

local sqrt = math.sqrt

-- Yards between report r and a point (map percent) on mapID, or nil on another map.
function W.Distance(r, mapID, x, y)
	if not (r and r.mapID and r.x and r.y and mapID and x and y) or r.mapID ~= mapID then return nil end
	local dx, dy = x - r.x, y - r.y
	if (tonumber(r.mapW) or 0) > 0 and (tonumber(r.mapH) or 0) > 0 then
		dx, dy = dx / 100 * r.mapW, dy / 100 * r.mapH
		return sqrt(dx * dx + dy * dy)
	end
	return sqrt(dx * dx + dy * dy) / W.FALLBACK_PCT * W.YARDS
end

-- The newest report for questID (nil = reports with no quest, e.g. a travel step) and kind (nil = any
-- kind) within `yards` of the point. Returns report, distance, index - or nil.
function W.Match(list, questID, kind, mapID, x, y, yards)
	yards = yards or W.YARDS
	for i = #(list or {}), 1, -1 do
		local r = list[i]
		if type(r) == "table" and r.questID == questID and (kind == nil or r.kind == kind) then
			local d = W.Distance(r, mapID, x, y)
			if d and d <= yards then return r, d, i end
		end
	end
	return nil
end

-- spots = { { map|mapID, x, y (map percent) }, ... } -> the ones not reported wrong, and how many went
function W.Filter(spots, list, questID, kind)
	local kept, dropped = {}, 0
	for _, s in ipairs(spots or {}) do
		if W.Match(list, questID, kind, s.map or s.mapID, s.x, s.y) then dropped = dropped + 1
		else kept[#kept + 1] = s end
	end
	return kept, dropped
end

-- A short note in plain text: no chat escapes ("|"), no control characters, cut to NOTE_MAX.
function W.CleanNote(s)
	if type(s) ~= "string" then return nil end
	s = s:gsub("|", "/"):gsub("%c", " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", "")
	if s == "" then return nil end
	if #s > W.NOTE_MAX then s = s:sub(1, W.NOTE_MAX) end
	return s
end

function W.Add(list, r, max)
	list[#list + 1] = r
	while #list > (max or W.MAX) do table.remove(list, 1) end
	return list
end

-- What the arrow's target is about: questID, kind, key - or nil when it isn't a quest spot or a
-- plan step (manual waypoint, travel, gathering). plan = ns.Plan (for a plan step's quest and stamp).
function W.FromTarget(t, plan)
	if not (t and t.mapID and t.x and t.y) then return nil end
	local k = t.kind
	if k == "claude" then
		local idx = tonumber(tostring(t.key or ""):match("^claude:(%d+)$")) or 1
		local w = plan and plan.waypoints and plan.waypoints[idx]
		local pk = w and w.pickup
		local q = w and (w.done or w.turnin or (type(pk) == "table" and pk[1]) or pk)
		return tonumber(q), "plan", ("plan:%s:%d"):format(tostring(plan and plan.updated or ""), idx)
	end
	local id = tonumber(t.questID) or tonumber(tostring(t.key or ""):match("^[aq](%d+)$"))
	if not id then return nil end
	if k == "pickup" then return id, "giver", "a" .. id end
	if k == "turnin" then return id, t.locKind == "objective" and "objective" or "turnin", "q" .. id end
	if k == "quest" then return id, t.locKind == "turnin" and "turnin" or "objective", "q" .. id end
	return nil
end

W.KIND_WORDS = { giver = "quest giver", turnin = "turn-in", objective = "objective spot", plan = "plan step" }

-- "the turn-in of The Night Watch (Duskwood 73.8, 43.5)"
function W.Describe(r, questName)
	if type(r) ~= "table" then return "?" end
	local what = W.KIND_WORDS[r.kind] or tostring(r.kind)
	local q = questName or (r.questID and ("quest " .. r.questID)) or nil
	local where = ("%s %.1f, %.1f"):format(r.zone or tostring(r.mapID), tonumber(r.x) or 0, tonumber(r.y) or 0)
	return ("the %s%s%s (%s)"):format(what, q and " of " or "", q or "", where)
end

-- Game side ---------------------------------------------------------------------------------------
function W.List()
	local db = ns.db
	if not db then return {} end
	if type(db.wrongSpots) ~= "table" then db.wrongSpots = {} end
	return db.wrongSpots
end

-- Reports by quest, rebuilt when the list changes (the arrow asks for every camp every 2 seconds).
local byQuest, seenList, seenN, seenLast
local function ForQuest(list, questID)
	if seenList ~= list or seenN ~= #list or seenLast ~= list[#list] then
		byQuest, seenList, seenN, seenLast = {}, list, #list, list[#list]
		for _, r in ipairs(list) do
			if type(r) == "table" and r.questID then
				local l = byQuest[r.questID] or {}
				l[#l + 1] = r
				byQuest[r.questID] = l
			end
		end
	end
	return byQuest[questID]
end

-- true when the player reported this exact spot (map percent) wrong for this quest and kind
function W.Excluded(questID, kind, mapID, x, y)
	local list = ns.db and ns.db.wrongSpots
	if not (list and list[1] and questID) then return false end
	local mine = ForQuest(list, questID)
	return mine ~= nil and W.Match(mine, questID, kind, mapID, x, y) ~= nil
end

-- The map's width and height in yards (from the client's world positions of its corners), or nil.
function W.MapSize(mapID)
	local _, ax, ay = ns.Map.World(mapID, 0, 0)
	local _, bx, by = ns.Map.World(mapID, 1, 1)
	if not (ax and bx) then return nil end
	local w, h = math.abs(ay - by), math.abs(ax - bx) -- world X runs north (map y), world Y west (map x)
	if w <= 0 or h <= 0 then return nil end
	return math.floor(w + 0.5), math.floor(h + 0.5)
end

local function QuestName(id)
	local q = id and ns.QuestData and ns.QuestData.Quest(id)
	if q and q.n then return q.n end
	for _, lq in ipairs(ns.State and ns.State.Quests() or {}) do
		if lq.id == id then return lq.title end
	end
end

local function Round1(v) return math.floor(v * 10 + 0.5) / 10 end

-- Build a report for the arrow's current target. Returns report or nil, reason.
function W.FromCurrent(note)
	local t = ns.Guide and ns.Guide.current
	local qid, kind, key = W.FromTarget(t, ns.Plan)
	if not kind then return nil, "notquest" end
	local q = qid and ns.QuestData and ns.QuestData.Quest(qid)
	local npcID = (kind == "giver" and q and q.s) or (kind == "turnin" and (t.npcID or (q and q.e))) or t.npcID
	local mw, mh = W.MapSize(t.mapID)
	local dist = ns.Map.FromPlayer(t.mapID, t.x, t.y)
	local fac = UnitFactionGroup("player")
	return {
		questID = qid, key = key, kind = kind, mapID = t.mapID, zone = ns.Map.Key(t.mapID),
		x = Round1(t.x * 100), y = Round1(t.y * 100), mapW = mw, mapH = mh,
		npcID = npcID, what = t.npc, note = W.CleanNote(note), time = time(), version = ns.version,
		distance = dist and math.floor(dist + 0.5) or nil, level = UnitLevel("player"),
		faction = fac == "Horde" and "H" or (fac == "Alliance" and "A" or nil),
	}
end

local UNDO = " |cffffff00/rob wrong undo|r reverts it."

function W.Mark(note)
	local r, why = W.FromCurrent(note)
	if not r then
		ns.Print(why == "notquest" and "Nothing to mark: the arrow isn't pointing at a quest giver, turn-in, objective or plan step."
			or "Nothing to mark.")
		return nil
	end
	W.Add(W.List(), r)
	local name = QuestName(r.questID)
	ns.Log("wrong_spot", W.Describe(r, name) .. (r.note and (": " .. r.note) or ""))
	local t = ns.Guide.current
	if r.kind == "plan" and t and t.kind == "claude" then
		ns.char.noteIndex = (tonumber(t.key:match("^claude:(%d+)$")) or ns.char.noteIndex or 1) + 1
	end
	ns.Print(("Marked wrong: %s - the arrow moves on.%s"):format(W.Describe(r, name), UNDO))
	if ns.Guide.InvalidateAvailable then ns.Guide.InvalidateAvailable() end ns.Guide:Recompute()
	return r
end

function W.Undo()
	local list = W.List()
	local r = table.remove(list)
	if not r then ns.Print("No wrong spots to undo.") return nil end
	-- a plan step you marked comes back if you haven't moved past it since
	local stamp, idx = tostring(r.key or ""):match("^plan:(.*):(%d+)$")
	idx = tonumber(idx)
	if idx and ns.Plan and tostring(ns.Plan.updated or "") == stamp and ns.char.noteIndex == idx + 1 then
		ns.char.noteIndex = idx
	end
	ns.Log("wrong_spot_undo", W.Describe(r, QuestName(r.questID)))
	ns.Print("Undone: " .. W.Describe(r, QuestName(r.questID)) .. " is back in the arrow's picks.")
	if ns.Guide.InvalidateAvailable then ns.Guide.InvalidateAvailable() end ns.Guide:Recompute()
	return r
end

W.LIST_SHOW = 10
function W.PrintList()
	local list = W.List()
	if #list == 0 then ns.Print("No wrong spots reported. Type |cffffff00/rob wrong [note]|r when the arrow points somewhere that's wrong.") return end
	ns.Print(("%d wrong spot(s) reported on this account (newest first):"):format(#list))
	for i = #list, math.max(1, #list - W.LIST_SHOW + 1), -1 do
		local r = list[i]
		ns.Print(("  %d. %s%s%s"):format(i, W.Describe(r, QuestName(r.questID)), r.note and (" - " .. r.note) or "",
			r.time and (" |cff999999" .. date("%Y-%m-%d", r.time) .. "|r") or ""))
	end
	if #list > W.LIST_SHOW then ns.Print(("  ...and %d older. /rob sync sends them all to your AI."):format(#list - W.LIST_SHOW)) end
end

function W.Clear()
	local n = #W.List()
	ns.db.wrongSpots = {}
	ns.Print(("Cleared %d wrong spot(s)."):format(n))
	if n > 0 then if ns.Guide.InvalidateAvailable then ns.Guide.InvalidateAvailable() end ns.Guide:Recompute() end
end

function W.Command(rest)
	rest = rest or ""
	local r = rest:lower()
	if r == "undo" then W.Undo()
	elseif r == "list" then W.PrintList()
	elseif r == "clear" then W.Clear()
	else W.Mark(rest) end
end
