-- Tooltip lines from our quest data: on mobs "Quest: The Night Watch  3/8", on items
-- "Needed for: ..." / "Starts a quest". Names are matched against your quest log objectives
-- (no GUID parsing: Forever obfuscates creature GUIDs, and unit identity can be secret).
local _, ns = ...
local QT = {}
ns.QuestTooltips = QT

-- Pure part (tested): lines for a name (mob or item) from the quest log.
function QT.LinesFor(name)
	local out = {}
	if type(name) ~= "string" or name == "" then return out end
	for _, q in ipairs(ns.State and ns.State.Quests() or {}) do
		for _, o in ipairs(q.objectives or {}) do
			if o.text and not o.done and o.text:find(name, 1, true) then
				local prog = (o.have and o.need) and (" %d/%d"):format(o.have, o.need) or ""
				out[#out + 1] = { text = ("Quest: %s%s"):format(q.title or "?", prog) }
			end
		end
	end
	return out
end

local function Safe(v)
	if issecretvalue and issecretvalue(v) then return nil end
	return v
end

-- Questie adds the same lines; stay quiet while it is loaded (until we replace it).
local function QuestieLoaded()
	local f = (C_AddOns and C_AddOns.IsAddOnLoaded) or IsAddOnLoaded
	return f and f("Questie") or false
end

local function AddLines(tt, name)
	if not (ns.db and ns.db.questTooltips ~= false) or QuestieLoaded() then return end
	for _, l in ipairs(QT.LinesFor(name)) do tt:AddLine(l.text, 1, 0.82, 0.1) end
end

ns:On("CG_READY", function()
	if not (TooltipDataProcessor and TooltipDataProcessor.AddTooltipPostCall and Enum and Enum.TooltipDataType) then return end
	TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Unit, function(tt)
		if tt ~= GameTooltip then return end
		local _, unit = tt:GetUnit()
		unit = Safe(unit)
		if not unit or UnitIsPlayer(unit) then return end
		local name = Safe(UnitName(unit))
		if name then ns.Safe("tooltip unit", AddLines, tt, name) end
	end)
	TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, function(tt)
		if tt ~= GameTooltip and tt ~= ItemRefTooltip then return end
		local name = Safe(tt.GetItem and select(1, tt:GetItem()))
		if name then ns.Safe("tooltip item", AddLines, tt, name) end
	end)
end)
