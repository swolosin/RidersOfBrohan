"""Load ClaudeGuideUI in a stub WoW environment (lupa) and check core behaviour."""
import os, sys
from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "ClaudeGuideUI")
fails = []


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def toc():
    out = []
    for line in open(os.path.join(ADDON, "ClaudeGuideUI.toc"), encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line.replace("\\", os.sep))
    return out


def boot(plan=None, cls="PRIEST"):
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(open(os.path.join(ROOT, "tests", "wow_stub.lua"), encoding="utf-8").read())
    lua.execute('function UnitClass() return "X", "%s" end' % cls)
    lua.execute("""
        function InCombatLockdown() return WOW.combat or false end
        function GetPhysicalScreenSize() return 2560, 1440 end
        UIParent = setmetatable({ _scale = 1 }, { __index = function(t, k)
            if k == "GetScale" then return function(s) return s._scale end end
            if k == "SetScale" then return function(s, v) s._scale = v end end
            if k == "GetWidth" then return function() return 1920 end end
            if k == "GetHeight" then return function() return 1080 end end
            return function() end end })
        WOW.events = {}
        local CF = CreateFrame
        function CreateFrame(...)
            local f = CF(...)
            rawset(f, "RegisterEvent", function(_, e) WOW.events[e] = true end)
            rawset(f, "SetScript", function(self, n, fn) rawset(self, "_" .. n, fn) end)
            WOW.lastFrame = f
            return f
        end
    """)
    ns = lua.table()
    for rel in toc():
        code = open(os.path.join(ADDON, rel), encoding="utf-8").read()
        if rel.endswith("UIPlan.lua") and plan:
            code = "local _, ns = ...\nns.UIPlan = " + plan
        fn = lua.execute("return function(...) " + code + "\nend")
        fn("ClaudeGuideUI", ns)
    lua.globals().CGUI_NS = ns
    return lua, ns


def fire(lua, ev, *args):
    lua.globals().CGUI_NS.Fire(lua.globals().CGUI_NS, ev, *args)


# ---- boot
lua, ns = boot()
fire(lua, "ADDON_LOADED", "ClaudeGuideUI")
fire(lua, "PLAYER_LOGIN")
check("loads and starts", ns.ready)
for e in ns.errors.values(): print("  err:", e.where, e.err[:300])
check("no module errors", len(list(ns.errors.values())) == 0)
check("profile keyed by First Last", ns.Settings.charKey == "Tester")
check("priest defaults to healer preset", ns.Settings.profile.preset == "HEALER")
check("pixel-perfect scale at 1440p", abs(ns.Scale.scale - 768 / 1440) < 1e-6 or abs(ns.Scale.scale - 2 * 768 / 1440) < 1e-6)
check("UIParent scaled", abs(lua.globals().UIParent._scale - ns.Scale.scale) < 1e-6)

S = ns.Settings
check("schema default", S.Get("general.fontSize") == 12)
S.Set("general.fontSize", 30)
check("clamped to max", S.Get("general.fontSize") == 18)
S.Set("general.fontSize", 12)
check("same as base stores no delta", S.profile.deltas["general.fontSize"] is None)
v, err = S.Set("general.accent", "purple")
check("bad choice rejected", v is None and "one of" in err)
v, err = S.Set("nope.nothing", 1)
check("unknown setting rejected", v is None)

# preset inheritance + class extras
P = ns.Presets
check("caster inherits ranged castbar", P.Value("CASTER", "unitframes.player.castbarCentre") is True)
check("tank inherits melee raid width", P.Value("TANK", "unitframes.raid.width") == 72)
check("priest class extra mana tick", P.Value("MELEE", "unitframes.player.manaTick") is True)
check("healer raid bottom-centre", P.Mover("HEALER", "raid") == "BOTTOM,0,170")
check("tank inherits melee player mover", P.Mover("TANK", "player") == "BOTTOM,-280,250")

# movers
M = ns.Movers
check("anchor top-right region", M.Anchor(1800, 1000, 1920, 1080)[0] == "TOPRIGHT")
check("anchor centre", M.Anchor(960, 540, 1920, 1080)[0] == "CENTER")
check("parse mover", M.Parse("BOTTOM,0,170")[0] == "BOTTOM")
check("parse rejects junk", M.Parse("middle-ish") is None)

# secure queue defers in combat
lua.execute("WOW.combat = true")
lua.execute("CGUI_NS.SecureQueue.Run(function() WOW.ran = (WOW.ran or 0) + 1 end, 'k')")
lua.execute("CGUI_NS.SecureQueue.Run(function() WOW.ran = (WOW.ran or 0) + 1 end, 'k')")
check("deferred in combat", lua.eval("WOW.ran") is None)
lua.execute("WOW.combat = false")
fire(lua, "PLAYER_REGEN_ENABLED")
check("runs once after combat (deduped by key)", lua.eval("WOW.ran") == 1)

# safe helpers (no secret API in the stub -> plain behaviour)
lua.execute("function UnitHealth() return 50 end function UnitHealthMax() return 200 end")
check("health percent fallback", lua.eval("CGUI_NS.Safe.HealthPercent('player')") == 25)
check("short numbers", lua.eval("CGUI_NS.Safe.Short(123456)") == "123K")
check("hide zero", lua.eval("CGUI_NS.Safe.HideZero(0)") == "")

# ---- AI plan preview + apply
plan = '{ id = "t1", why = "you heal in dungeons", preset = "TANK", changes = { ["general.fontSize"] = 14, ["bogus.path"] = 1 }, movers = { raid = "LEFT,30,0" } }'
lua, ns = boot(plan, "WARRIOR")
fire(lua, "ADDON_LOADED", "ClaudeGuideUI")
fire(lua, "PLAYER_LOGIN")
diff = list(ns.AIBridge.Diff().values())
check("warrior defaults to melee", ns.Settings.profile.preset == "MELEE")
check("diff shows layout change", any("Layout" in d and "Tank" in d for d in diff))
check("diff shows font size", any("Font size: 12 -> 14" in d for d in diff))
check("diff flags unknown setting", any("bogus.path" in d for d in diff))
check("diff shows move", any("Move raid to LEFT,30,0" in d for d in diff))
check("nothing applied before yes", ns.Settings.Get("general.fontSize") == 12)
lua.execute("WOW.combat = true")
ok = ns.AIBridge.Apply()
check("apply refused in combat", ok[0] is False if isinstance(ok, tuple) else ok is False)
lua.execute("WOW.combat = false")
lua.globals().SlashCmdList.CGUI("setup yes")
check("applied preset", ns.Settings.profile.preset == "TANK")
check("applied setting", ns.Settings.Get("general.fontSize") == 14)
check("applied mover", ns.Settings.profile.movers.raid == "LEFT,30,0")
check("no diff after apply", len(list(ns.AIBridge.Diff().values())) <= 1)  # only the skipped-unknown line remains
lua.globals().SlashCmdList.CGUI("reset")
check("reset drops deltas", ns.Settings.Get("general.fontSize") == 12 and ns.Settings.profile.movers.raid is None)
lua.globals().SlashCmdList.CGUI("layout healer")
check("layout command", ns.Settings.profile.preset == "HEALER")
snap = ns.AIBridge.Snapshot()
check("snapshot has screen + preset", snap.screen[1] == 2560 and snap.preset == "HEALER")

print()
print("All UI tests passed." if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
