local _, ns = ...

local function Help()
	ns.Print("/cgui - settings window")
	ns.Print("/cgui setup - see your AI's UI setup  |  /cgui setup yes - apply it")
	ns.Print("/cgui move - move frames  |  /cgui layout <melee|ranged|caster|tank|healer>")
	ns.Print("/cgui set <setting> <value>  |  /cgui reset [module] - drop your changes  |  /cgui profile <name>  |  /cgui errors")
end

SLASH_CGUI1 = "/cgui"
SlashCmdList.CGUI = function(msg)
	local cmd, rest = strtrim(msg or ""):match("^(%S*)%s*(.-)$")
	cmd = (cmd or ""):lower()
	if cmd == "setup" then
		if rest:lower() == "yes" then ns.AIBridge.Apply() else ns.AIBridge.Show() end
	elseif cmd == "move" then
		ns.Movers.Unlock(not ns.Movers.unlocked)
	elseif cmd == "layout" then
		local ok, err = ns.Settings.SetPreset(rest:upper())
		if ok then ns.Settings.RefreshDirty() ns.Movers:Refresh() ns.Print("Layout: " .. ns.Presets.list[ok].label)
		else ns.Print(err) end
	elseif cmd == "reset" then
		if rest ~= "" then ns.Settings.Reset(rest) else ns.Settings.Reset() ns.Movers.Reset() end
		ns.Print("Back to the " .. (ns.Presets.list[ns.Settings.profile.preset] or {}).label .. " layout.")
	elseif cmd == "profile" then
		if rest == "" then ns.Print("Profiles: " .. table.concat(ns.Settings.ProfileNames(), ", ") .. " (using " .. ns.Settings.profileName .. ")")
		else ns.Settings.SelectProfile(rest) ns.Settings.Reset() ns.Movers:Refresh() ns.Print("Profile: " .. rest) end
	elseif cmd == "set" then
		local path, value = rest:match("^(%S+)%s+(.+)$")
		if not path then ns.Print("Usage: /cgui set <setting> <value>  e.g. /cgui set actionbars.enabled true") return end
		local num = tonumber(value)
		local v, err = ns.Settings.Set(path, num or (value == "true" and true) or (value == "false" and false) or value)
		if v == nil then ns.Print(err) return end
		ns.Settings.RefreshDirty()
		local def = ns.Settings.schema[path]
		ns.Print(("%s = %s%s"):format(def.label or path, tostring(v), def.desc and def.desc:find("reload") and " (|cffffff00/reload|r to apply)" or ""))
	elseif cmd == "errors" then
		if #ns.errors == 0 then ns.Print("No errors.") end
		for _, e in ipairs(ns.errors) do ns.Print(e.where .. ": " .. e.err:sub(1, 200)) end
	elseif cmd == "" or cmd == "config" or cmd == "options" then
		ns.Config.Toggle()
	else
		Help()
	end
end
