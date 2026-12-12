-- RidersOfBrohan: crowded camp nudge. Forever's layers are busy and respawns are slow, so a kill or
-- collect camp can sit empty for a long time. When the arrow's step is a kill / collect quest, you
-- are at its spot, and the quest's counts haven't gone up for WAIT seconds, say once (per quest, per
-- session) that the camp looks busy and offer /rob skip, which parks the quest for 5 minutes while
-- the arrow sends you to the next thing.
-- Reads only: the quest log counts (C_QuestLog.GetQuestObjectives), the arrow's goal and your position.
-- Escort quests: our data has no escort flag (RidersOfBrohan_Data), so there's no escort note here.
local _, ns = ...

local C = {}
ns.Crowded = C

C.WAIT = 8 * 60   -- seconds without progress at the camp before we say it (UNCONFIRMED: tune from play)
C.NEAR = 150      -- yards from the step's spot that count as "at the camp" (or the step's radius if bigger)
C.EVERY = 5       -- seconds between checks

-- Pure (tested): is it time to say it? last = when the counts last went up (or you arrived),
-- now = current time, near = at the camp now.
function C.Due(last, now, near, wait)
	return near and last ~= nil and now - last >= (wait or C.WAIT) or false
end

-- Pure given st (tested): advance the watch for one check. st = {} kept between checks; key = the
-- step's key; count = the quest's summed objective counts; near = at the camp. The clock only runs
-- while you're at the camp: progress, a new step, or leaving starts it again. Returns Due(...).
function C.Step(st, key, count, near, now, wait)
	if st.key ~= key then
		st.key, st.count, st.last = key, count, now
	elseif count ~= st.count then
		st.count, st.last = count, now -- went up (progress) or down (items used): either way, start over
	end
	if not near then st.last = now end
	return C.Due(st.last, now, near, wait)
end

-- The quest the arrow is working on, if the step is a kill / collect objective: questID or nil
function C.QuestOf(t)
	if not t then return nil end
	local id = t.questID or t.extraID or tonumber(tostring(t.key or ""):match("^q(%d+)$"))
	if not id and t.kind == "claude" then -- an AI plan step that waits on a quest's objectives
		local w = ns.Plan and ns.Plan.waypoints and ns.Plan.waypoints[ns.char.noteIndex or 1]
		id = w and w.done
	end
	if not id or (t.kind ~= "quest" and t.kind ~= "claude") then return nil end
	local QD = ns.QuestData
	local q = QD and QD.Ready() and QD.Quest(id)
	if q then
		local kind = QD.db.DB.QuestKind(q)
		if kind ~= "kill" and kind ~= "collect" then return nil end
	end
	return id
end

-- Summed counts of the quest's objectives, and whether any is still open
function C.Count(id)
	local sum, open = 0, false
	local ok, objs = pcall(C_QuestLog.GetQuestObjectives, id)
	for _, o in ipairs(ok and type(objs) == "table" and objs or {}) do
		sum = sum + (tonumber(o.numFulfilled) or 0)
		if not o.finished and (tonumber(o.numRequired) or 0) >= 1 then open = true end
	end
	return sum, open
end

local st, said, acc = {}, {}, 0
function C.Reset() st, said, acc = {}, {}, 0 end

function C.Message(title, canSkip)
	return ("No progress on |cffffd100%s|r for %d minutes: the camp looks busy. Try your next step and come back%s."):format(
		title or "this quest", math.floor(C.WAIT / 60 + 0.5), canSkip and " (|cffffff00/rob skip|r parks it for 5 minutes)" or "")
end

function C.Tick(elapsed)
	acc = acc + elapsed
	if acc < C.EVERY then return end
	acc = 0
	if not ns.Active() or ns.db.crowdNudge == false or InCombatLockdown() then return end
	local t = ns.Guide.current
	local id = C.QuestOf(t)
	if not id then st = {} return end
	local count, open = C.Count(id)
	if not open then st = {} return end
	local near = false
	if t.mapID and t.x and not UnitIsDeadOrGhost("player") then
		local d = ns.Map.FromPlayer(t.mapID, t.x, t.y)
		near = d ~= nil and d <= math.max(C.NEAR, t.radius or 0)
	end
	local key = "q" .. id
	if C.Step(st, key, count, near, GetTime()) and not said[key] then
		said[key] = true
		ns.Say(C.Message(t.title, t.kind == "quest"), "crowded:" .. key)
		ns.Log("crowded", ("%s (%d): no progress for %d min at its camp"):format(tostring(t.title), id, math.floor(C.WAIT / 60 + 0.5)))
	end
end

ns:On("CG_READY", function() ns.OnTick("crowded", C.Tick) end)
