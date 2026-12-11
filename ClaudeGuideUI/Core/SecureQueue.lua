-- Secure frames (bars, unit buttons, headers) may only change out of combat.
-- Everything that touches them goes through here: runs now, or right after combat ends.
local _, ns = ...
local Q = { pending = {} }
ns.SecureQueue = Q

local function InCombat() return InCombatLockdown and InCombatLockdown() end

-- key: optional, a later call with the same key replaces the earlier one (no duplicate work)
function Q.Run(fn, key)
	if not InCombat() then
		local ok, err = xpcall(fn, tostring)
		if not ok then ns.Error("secure " .. tostring(key or "?"), err) end
		return true
	end
	if key then
		for i, e in ipairs(Q.pending) do
			if e.key == key then table.remove(Q.pending, i) break end
		end
	end
	table.insert(Q.pending, { fn = fn, key = key })
	return false
end

function Q.Flush()
	local list = Q.pending
	Q.pending = {}
	for _, e in ipairs(list) do
		local ok, err = xpcall(e.fn, tostring)
		if not ok then ns.Error("secure " .. tostring(e.key or "?"), err) end
	end
end

ns:On("PLAYER_REGEN_ENABLED", function() Q.Flush() end)
