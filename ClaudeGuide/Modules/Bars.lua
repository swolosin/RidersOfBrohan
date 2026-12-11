-- ClaudeGuide: read your action bars + keybinds (for the AI to see your layout), and apply a
-- small bar plan the AI writes (ns.ClaudeNotes.bars / .macros) - only when YOU type /cg bars yes,
-- only out of combat, and by default only into EMPTY slots (your layout is never reshuffled).
local _, ns = ...
local Bars = {}
ns.Bars = Bars

-- binding command prefix -> first action slot (Blizzard bars; ElvUI bars 1-6 use these too)
local BINDINGS = {
	{ "ACTIONBUTTON", 1 },            -- main bar 1-12
	{ "MULTIACTIONBAR3BUTTON", 25 },  -- right bar
	{ "MULTIACTIONBAR4BUTTON", 37 },  -- right bar 2
	{ "MULTIACTIONBAR2BUTTON", 49 },  -- bottom right
	{ "MULTIACTIONBAR1BUTTON", 61 },  -- bottom left
	{ "MULTIACTIONBAR5BUTTON", 145 },
	{ "MULTIACTIONBAR6BUTTON", 157 },
	{ "MULTIACTIONBAR7BUTTON", 169 },
}

local function Keys(slot)
	local out = {}
	local function add(cmd)
		if not GetBindingKey then return end
		for _, k in ipairs({ GetBindingKey(cmd) }) do out[#out + 1] = k end
	end
	for _, b in ipairs(BINDINGS) do
		local i = slot - b[2] + 1
		if i >= 1 and i <= 12 then add(b[1] .. i) end
	end
	local bar, btn = math.floor((slot - 1) / 12) + 1, (slot - 1) % 12 + 1
	add(("ELVUIBAR%dBUTTON%d"):format(bar, btn))           -- ElvUI's own bars
	return #out > 0 and table.concat(out, " ") or nil
end

local function ActionName(slot)
	local t, id = GetActionInfo(slot)
	if not t then return nil end
	if t == "spell" then
		local n = C_Spell and C_Spell.GetSpellName and C_Spell.GetSpellName(id)
		local sub = C_Spell and C_Spell.GetSpellSubtext and C_Spell.GetSpellSubtext(id)
		return t, n and (sub and sub ~= "" and (n .. " (" .. sub .. ")") or n) or tostring(id)
	elseif t == "macro" then
		local name = GetMacroInfo and GetMacroInfo(id)
		return t, name or (GetActionText and GetActionText(slot)) or tostring(id)
	elseif t == "item" then
		local n = C_Item and C_Item.GetItemNameByID and C_Item.GetItemNameByID(id)
		return t, n or tostring(id)
	end
	return t, tostring(id)
end

-- { [slot] = { type, name, keys } } for every slot that has an action or a keybind
function Bars.Snapshot()
	local slots = {}
	for slot = 1, 180 do
		local t, name = ActionName(slot)
		local keys = Keys(slot)
		if t or keys then slots[#slots + 1] = { slot = slot, type = t, name = name, keys = keys } end
	end
	local macros = {}
	if GetNumMacros and GetMacroInfo then
		local acct, char = GetNumMacros()
		local function add(i)
			local name, _, body = GetMacroInfo(i)
			if name then macros[#macros + 1] = { index = i, name = name, body = body } end
		end
		for i = 1, acct or 0 do add(i) end
		for i = 121, 120 + (char or 0) do add(i) end
	end
	return { slots = slots, macros = macros }
end

-- name -> spellID (highest rank you know, or the unranked spell)
local function FindSpell(name)
	local best = ns.Ranks.BestKnown()[name]
	if best then return best.id end
	local SB = C_SpellBook
	if not (SB and SB.GetNumSpellBookSkillLines) then return nil end
	local bank = (Enum and Enum.SpellBookSpellBank and Enum.SpellBookSpellBank.Player) or 0
	for line = 1, (SB.GetNumSpellBookSkillLines() or 0) do
		local info = SB.GetSpellBookSkillLineInfo(line)
		if type(info) == "table" then
			local off = info.itemIndexOffset or 0
			for i = off + 1, off + (info.numSpellBookItems or 0) do
				local ok, item = pcall(SB.GetSpellBookItemInfo, i, bank)
				if ok and type(item) == "table" and item.name == name and item.spellID then return item.spellID end
			end
		end
	end
	return nil
end

local function UpsertMacro(m)
	local idx = GetMacroIndexByName(m.name)
	if idx and idx > 0 then
		EditMacro(idx, nil, nil, m.body)
		return idx, "updated"
	end
	local ok, new = pcall(CreateMacro, m.name, m.icon or "INV_MISC_QUESTIONMARK", m.body, m.perCharacter ~= false)
	if ok and new then return new, "created" end
	return nil, "no free macro slot"
end

-- Preview (doIt=false) or apply the AI's bar plan.
function Bars.Apply(doIt)
	local notes = ns.ClaudeNotes or {}
	local macros, bars = notes.macros or {}, notes.bars or {}
	if #macros == 0 and #bars == 0 then
		ns.Print("No bar plan. Ask your AI to set one (it sees your bars after /cg sync).")
		return 0
	end
	if doIt and InCombatLockdown() then ns.Print("Not in combat - try again after the fight.") return 0 end
	if doIt and GetCursorInfo() then ns.Print("Empty your cursor first.") return 0 end
	local done = 0
	for _, m in ipairs(macros) do
		if doIt then
			local _, what = UpsertMacro(m)
			ns.Print(("Macro |cffffff00%s|r %s."):format(m.name, what))
		else
			ns.Print(("Macro |cffffff00%s|r: %s"):format(m.name, (m.body or ""):gsub("\n", " | ")))
		end
	end
	for _, b in ipairs(bars) do
		local slot = tonumber(b.slot)
		local label = ("slot %s%s"):format(tostring(slot), Keys(slot or 0) and (" [" .. Keys(slot) .. "]") or "")
		local _, current = ActionName(slot or 0)
		local what = b.spell or b.macro
		if not slot or slot < 1 or slot > 180 or not what then
			ns.Print("Skipped a bad bar entry.")
		elseif current and not b.replace then
			ns.Print(("%s: kept |cffaaaaaa%s|r (not empty) - %s not placed"):format(label, current, what))
		elseif doIt then
			local ok
			if b.spell then
				local id = FindSpell(b.spell)
				if id then
					if C_Spell and C_Spell.PickupSpell then C_Spell.PickupSpell(id) else PickupSpell(id) end
					ok = true
				end
			else
				local idx = GetMacroIndexByName(b.macro)
				if idx and idx > 0 then PickupMacro(idx) ok = true end
			end
			if ok and GetCursorInfo() then
				PlaceAction(slot)
				ClearCursor()
				done = done + 1
				ns.Print(("%s <- |cff00ff00%s|r"):format(label, what))
			else
				ClearCursor()
				ns.Print(("%s: you don't know |cffff4040%s|r yet"):format(label, what))
			end
		else
			ns.Print(("%s <- %s%s"):format(label, what, current and (" (replaces " .. current .. ")") or ""))
		end
	end
	if not doIt then ns.Print("Type |cffffff00/cg bars yes|r to apply (out of combat).") end
	ns.Log("bars", doIt and ("applied " .. done) or "preview")
	return done
end
