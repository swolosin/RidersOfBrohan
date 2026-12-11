-- RidersOfBrohan: keep action bars on the highest spell rank you know.
-- Forever keeps every rank in the spellbook (Classic ranks), and bars don't upgrade on their own.
-- When you learn a new rank, every bar slot holding an older rank of that spell is swapped
-- for the new one. Out of combat only (bars are protected in combat); it waits for combat to end.
local _, ns = ...
local Ranks = {}
ns.Ranks = Ranks

local MAX_SLOT = 180
local pending = false

local function RankOf(sub) return tonumber(sub and sub:match("(%d+)")) end

local function SpellName(id) return C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(id) end
local function SpellRank(id) return RankOf(C_Spell and C_Spell.GetSpellSubtext and C_Spell.GetSpellSubtext(id)) end

local function PickupSpellID(id)
	if C_Spell and C_Spell.PickupSpell then C_Spell.PickupSpell(id) return true end
	if _G.PickupSpell then _G.PickupSpell(id) return true end
	return false
end

-- spell name -> { id, rank } for the highest rank in your spellbook
function Ranks.BestKnown()
	local best = {}
	local SB = C_SpellBook
	if not (SB and SB.GetNumSpellBookSkillLines and SB.GetSpellBookSkillLineInfo and SB.GetSpellBookItemInfo) then return best end
	local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
	for line = 1, (SB.GetNumSpellBookSkillLines() or 0) do
		local info = SB.GetSpellBookSkillLineInfo(line)
		if type(info) == "table" and not info.shouldHide then
			local offset = info.itemIndexOffset or 0
			for i = offset + 1, offset + (info.numSpellBookItems or 0) do
				local ok, item = pcall(SB.GetSpellBookItemInfo, i, bank)
				if ok and type(item) == "table" and item.name and item.spellID and not item.isPassive then
					local r = RankOf(item.subName)
					local b = best[item.name]
					if r and (not b or r > b.rank) then best[item.name] = { id = item.spellID, rank = r } end
				end
			end
		end
	end
	return best
end

-- Returns a list of { slot, name, from, to } that are (or would be) upgraded.
function Ranks.Upgrade(dryRun)
	if InCombatLockdown and InCombatLockdown() then pending = true return {} end
	if GetCursorInfo and GetCursorInfo() then return {} end -- don't fight the player's cursor
	local best, done = Ranks.BestKnown(), {}
	for slot = 1, MAX_SLOT do
		local kind, id = GetActionInfo(slot)
		if kind == "spell" and id then
			local name, r = SpellName(id), SpellRank(id)
			local b = name and best[name]
			if r and b and b.rank > r and b.id ~= id then
				done[#done + 1] = { slot = slot, name = name, from = r, to = b.rank }
				if not dryRun and PickupSpellID(b.id) then
					PlaceAction(slot)
					ClearCursor()
				end
			end
		end
	end
	return done
end

function Ranks.Run(manual)
	local done = Ranks.Upgrade(false)
	if #done == 0 then
		if manual then ns.Print(pending and "In combat - I'll update your bars when it ends." or "Action bars already use your highest ranks.") end
		return
	end
	local seen, parts = {}, {}
	for _, d in ipairs(done) do
		local k = d.name .. d.to
		if not seen[k] then seen[k] = true parts[#parts + 1] = ("%s %d->%d"):format(d.name, d.from, d.to) end
	end
	ns.Print(("Updated %d bar slot(s) to your new ranks: %s"):format(#done, table.concat(parts, ", ")))
	ns.Log("ranks", "bars upgraded: " .. table.concat(parts, ", "))
end

local queued = false
local function Soon()
	if not ns.db.autoRanks or queued then return end
	queued = true
	C_Timer.After(1, function() queued = false ns.Safe("ranks", Ranks.Run, false) end)
end

ns:On("SPELLS_CHANGED", Soon)
ns:On("LEARNED_SPELL_IN_SKILL_LINE", Soon)
ns:On("PLAYER_REGEN_ENABLED", function()
	if pending then pending = false Soon() end
end)
ns:On("CG_READY", Soon)
