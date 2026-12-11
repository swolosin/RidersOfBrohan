-- Empty starting values. The personal files loaded after this (Data\Plan.lua written by your AI,
-- Data\Companion.lua written by the companion app) replace them when they exist. Those files are
-- per player and never committed (.gitignore); the installer creates blank ones.
local _, ns = ...

ns.Plan = {
	updated = "",
	message = "No plan yet: type /rob sync, then ask your AI assistant to 'plan my session', then /reload.",
	waypoints = {},
	tips = {},
}
ns.SkipQuests = {}
ns.SellPlan = {}
ns.Companion = { state = "none" }
