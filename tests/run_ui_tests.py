"""Load RidersOfBrohan_UI in a stub WoW environment (lupa) and check core behaviour."""
import os, sys
from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "RidersOfBrohan_UI")
fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or detail == "" else f"  -> {detail}"))
    if not cond:
        fails.append(name)


def toc():
    out = []
    for line in open(os.path.join(ADDON, "RidersOfBrohan_UI.toc"), encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and os.path.exists(os.path.join(ADDON, line.replace("\\", os.sep))):
            out.append(line.replace("\\", os.sep))  # Data/UIPlan.lua is per player and may be absent
    return out


def boot(plan=None, cls="PRIEST", pre=""):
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
        -- Frame mock: CamelCase methods exist (no-ops unless defined), lowercase fields are plain data.
        local Obj
        local methods = {}
        function methods:GetName() return self._name end
        function methods:SetSize(w, h) self._w, self._h = w, h end
        function methods:SetWidth(w) self._w = w end
        function methods:SetHeight(h) self._h = h end
        function methods:GetWidth() return self._w or 0 end
        function methods:GetHeight() return self._h or 0 end
        function methods:Show() self._shown = true end
        function methods:Hide() self._shown = false end
        function methods:IsShown() return self._shown ~= false end
        function methods:SetShown(v) self._shown = not not v end
        function methods:SetScript(n, fn) self["_" .. n] = fn end
        function methods:GetScript(n) return self["_" .. n] end
        function methods:HookScript(n, fn) self["_hook" .. n] = fn end
        function methods:RegisterEvent(e) WOW.events[e] = true end
        function methods:SetText(t) self._text = t end
        function methods:GetText() return self._text end
        function methods:SetFormattedText(f, ...) self._text = f:format(...) end
        function methods:SetAttribute(k, v) self._attr = self._attr or {} self._attr[k] = v end
        function methods:GetAttribute(k) return self._attr and self._attr[k] end
        function methods:SetMinMaxValues(a, b) self._min, self._max = a, b end
        function methods:SetValue(v) self._value = v end
        function methods:GetValue() return self._value end
        function methods:SetAlpha(a) self._alpha = a end
        function methods:GetAlpha() return self._alpha or 1 end
        function methods:GetFrameLevel() return 1 end
        function methods:GetStatusBarTexture() self._sbt = self._sbt or Obj() return self._sbt end
        function methods:CreateTexture() return Obj() end
        function methods:CreateFontString() return Obj() end
        function methods:SetPoint(p, rel, rp, x, y) self._point = { p, rel, rp, x, y } end
        function methods:GetPoint() local p = self._point or {} return p[1], p[2], p[3], p[4], p[5] end
        function methods:SetStatusBarColor(r, g, b) self._color = { r, g, b } end
        Obj = function(name)
            local o = { _name = name }
            return setmetatable(o, { __index = function(t, k)
                if methods[k] then return methods[k] end
                if type(k) == "string" and (k:match("^Set%u") or k:match("^Get%u") or k:match("^Is%u") or k:match("^Create%u") or k:match("^Register") or k:match("^Unregister")
                    or k:match("^Enable") or k:match("^Disable") or k:match("^Clear") or k:match("^Start") or k:match("^Stop") or k:match("^Add%u") or k:match("^Can%u")) then return function() end end
                return nil
            end })
        end
        WOW.Obj = Obj
        function CreateFrame(kind, name, parent, template)
            if kind == "AuraContainer" and not WOW.auraWidget then error("Unknown frame type 'AuraContainer'") end
            local f = Obj(name)
            f._kind, f._template = kind, template
            if name then _G[name] = f end
            WOW.lastFrame = f
            return f
        end
        function RegisterUnitWatch(f) f._watched = true end
        function RegisterStateDriver(f, k, v) f._driver = f._driver or {} f._driver[k] = v end
        function UnitGroupRolesAssigned() return "HEALER" end
        function GetBindingKey(name) if name == "ACTIONBUTTON1" then return "1" end end
        function SetOverrideBindingClick(owner, prio, key, btn) WOW.overrides = WOW.overrides or {} WOW.overrides[key] = btn end
        function ClearOverrideBindings() end
        function HasAction(slot) return slot == 1 end
        function GetActionTexture() return 136243 end
        function GetActionCooldown() return 0, 0, 1 end
        function IsUsableAction() return true, false end
        function ActionHasRange() return false end
        function IsCurrentAction() return false end
        function IsAutoRepeatAction() return false end
        function GetActionCount() return 0 end
        function IsConsumableAction() return false end
        function IsStackableAction() return false end
        function GetActionText() return nil end
        C_Container = { GetContainerNumSlots = function(b) return b == 0 and 16 or 6 end, GetContainerNumFreeSlots = function() return 2 end,
            GetContainerItemInfo = function(b, s) if b == 1 and s == 1 then return { itemID = 6265, stackCount = 1 } end end }
        function GetInventoryItemDurability(slot) if slot == 5 then return 10, 50 end if slot == 1 then return 40, 40 end end
        function GetNetStats() return 0, 0, 45, 60 end
        function GetFramerate() return 59.7 end
        function GetMaxPlayerLevel() return 60 end
        function UnitExists(u) return WOW.units and WOW.units[u] ~= nil end
        function UnitHealth(u) return WOW.units[u].hp end
        function UnitHealthMax(u) return WOW.units[u].max end
        function UnitPower() return 50 end
        function UnitPowerMax() return 100 end
        function UnitPowerType() return 0, "MANA" end
        function UnitIsPlayer() return true end
        function UnitIsDeadOrGhost() return false end
        function UnitIsConnected() return true end
        function UnitInParty() return false end
        function UnitInRaid() return false end
        function GetRaidTargetIndex() return nil end
        function UnitCastingInfo(u) local c = WOW.casts and WOW.casts[u] if c then return c.name, "", 136243, c.s, c.e, false, 1, c.ni, 589 end end
        function UnitChannelInfo() return nil end
        RAID_CLASS_COLORS = { PRIEST = { r = 1, g = 1, b = 1 }, WARRIOR = { r = 0.78, g = 0.61, b = 0.43 } }
    """)
    lua.execute(pre)
    ns = lua.table()
    for rel in toc():
        code = open(os.path.join(ADDON, rel), encoding="utf-8").read()
        if rel.endswith("UIPlan.lua") and plan:
            code = "local _, ns = ...\nns.UIPlan = " + plan
        fn = lua.execute("return function(...) " + code + "\nend")
        fn("RidersOfBrohan_UI", ns)
    lua.globals().ROBUI_NS = ns
    return lua, ns


def fire(lua, ev, *args):
    lua.globals().ROBUI_NS.Fire(lua.globals().ROBUI_NS, ev, *args)


# ---- boot
lua, ns = boot()
fire(lua, "ADDON_LOADED", "RidersOfBrohan_UI")
fire(lua, "PLAYER_LOGIN")
check("loads and starts", ns.ready)
errs = [e for e in ns.errors.values() if "AuraContainer" not in e.err]
for e in errs: print("  err:", e.where, e.err[:300])
check("no module errors", len(errs) == 0)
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
lua.execute("ROBUI_NS.SecureQueue.Run(function() WOW.ran = (WOW.ran or 0) + 1 end, 'k')")
lua.execute("ROBUI_NS.SecureQueue.Run(function() WOW.ran = (WOW.ran or 0) + 1 end, 'k')")
check("deferred in combat", lua.eval("WOW.ran") is None)
lua.execute("WOW.combat = false")
fire(lua, "PLAYER_REGEN_ENABLED")
check("runs once after combat (deduped by key)", lua.eval("WOW.ran") == 1)

# safe helpers (no secret API in the stub -> plain behaviour)
lua.execute("function UnitHealth() return 50 end function UnitHealthMax() return 200 end")
check("health percent fallback", lua.eval("ROBUI_NS.Safe.HealthPercent('player')") == 25)
check("short numbers", lua.eval("ROBUI_NS.Safe.Short(123456)") == "123K")
check("hide zero", lua.eval("ROBUI_NS.Safe.HideZero(0)") == "")

# ---- unit frames
lua.execute('WOW.units = { player = { hp = 300, max = 1200 }, target = { hp = 50, max = 100 } }')
lua.execute('function UnitHealth(u) return WOW.units[u].hp end function UnitHealthMax(u) return WOW.units[u].max end')
UF = ns.UnitFrames
check("unit frames built", UF.frames.player is not None and UF.frames.target is not None and UF.frames.pet is not None)
pf = UF.frames.player
check("secure unit button", "SecureUnitButtonTemplate" in pf._template and pf._attr["unit"] == "player")
check("watched by state driver", pf._watched is True)
UF.UpdateAll(pf)
check("health bar fed raw values", pf.Health._max == 1200 and pf.Health._value == 300)
check("percent text", pf.HealthText._text == "25%")
check("power shown", pf.Power._max == 100 and pf.Power._value == 50)
check("player castbar mover registered", ns.Movers["items"]["playerCastbar"] is not None)
ns.Settings.Set("unitframes.healthText", "both")
UF.UpdateAll(pf)
check("both text", pf.HealthText._text == "300 | 25%")
lua.execute('WOW.casts = { player = { name = "Smite", s = 1000000, e = 1002500, ni = false } }')
fire(lua, "UNIT_SPELLCAST_START", "player")
cb = UF.frames.player.Castbar
check("castbar shows cast", cb.holder._shown is True and cb.Text._text == "Smite")
lua.execute('WOW.casts = {}')
fire(lua, "UNIT_SPELLCAST_STOP", "player")
check("castbar hides after cast", cb.holder._shown is False)
ns.Settings.Set("unitframes.width", 300)
ns.Settings.RefreshDirty()
check("refresh resizes", abs(pf._w - ns.Scale.Snap(300)) < 1e-6)
check("healer preset centres castbar", ns.Castbar.DefaultPos("player") == "BOTTOM,0,190")

# ---- group frames
GF = ns.GroupFrames
party, raid = GF.headers["party"], GF.headers["raid"]
check("party header secure", party is not None and party._template == "SecureGroupHeaderTemplate")
check("party hidden in raids", "[@raid6,exists] hide" in party._driver["visibility"])
check("raid shows at 6+", raid._driver["visibility"].startswith("[@raid6,exists] show"))
check("healer preset: party across (bottom-centre)", party._attr["point"] == "LEFT")
check("raid 8 groups x 5", raid._attr["maxColumns"] == 8 and raid._attr["unitsPerColumn"] == 5)
check("button init snippet sets size from header", "cg-width" in party._attr["initialConfigFunction"])
# simulate the header creating a button
btn = lua.eval('CreateFrame("Button", "ROBUI_partyUnitButton1")')
party.InitButton(party, "ROBUI_partyUnitButton1")
check("button styled", btn.Health is not None and btn.healthTextKey == "unitframes.raid.healthText")
ns.Settings.Set("unitframes.raid.sort", "ROLE")
ns.Settings.RefreshDirty()
check("sort by role", raid._attr["groupBy"] == "ASSIGNEDROLE")
check("raid 21+ keeps 8 groups", raid._attr["groupFilter"] == "1,2,3,4,5,6,7,8")

# ---- auras: without the widget the module must step aside (Blizzard buffs stay)
check("auras fall back without AuraContainer", len(list(ns.Auras.containers.keys())) == 0 and any("AuraContainer" in e.err for e in ns.errors.values()))

# ---- action bars: off by default; built when enabled
check("action bars off by default", ns.ActionBars.enabled is False and len(list(ns.ActionBars.buttons.values())) == 0)
check("priest paging: shadowform -> page 7", "[form:1] 7;" in ns.ActionBars.PageDriver("PRIEST") and ns.ActionBars.PageDriver("PRIEST").endswith(" 1"))
check("warrior stances page 7/8/9", "[bonusbar:3] 9;" in ns.ActionBars.PageDriver("WARRIOR"))
check("short keys", ns.ActionBars.ShortKey("SHIFT-BUTTON4") == "SM4" and ns.ActionBars.ShortKey("CTRL-1") == "C1")
lua.globals().SlashCmdList.ROBUI("set actionbars.enabled true")
check("/robui set works", ns.Settings.Get("actionbars.enabled") is True)
lua.globals().SlashCmdList.ROBUI("set actionbars.rows 9")
check("/robui set clamps", ns.Settings.Get("actionbars.rows") == 3)

# ---- nameplates
NPm = ns.Nameplates
check("threat colours off by default (healer)", NPm.ThreatColor(3, False) is None)
ns.Settings.Set("nameplates.threatColors", True)
check("dps: red when it's on you", list(NPm.ThreatColor(3, False).values()) == [0.9, 0.2, 0.2])
check("tank: green when you hold it", list(NPm.ThreatColor(3, True).values()) == [0.25, 0.8, 0.35])
check("tank: red when loose", list(NPm.ThreatColor(0, True).values()) == [0.9, 0.2, 0.2])
ns.Settings.Set("nameplates.threatColors", False)
lua.execute("function ROBUI_QuestLog() return { { objectives = { { text = 'Skeletal Warrior slain: 3/8', done = false, have = 3, need = 8 } } } } end")
check("quest mark with progress", NPm.QuestMark("Skeletal Warrior") == "3/8")
check("no mark for other mobs", NPm.QuestMark("Murloc") is None)
lua.execute("ROBUI_QuestLog = nil")

# ---- info bar
IBm = ns.InfoBar
check("bags counted", tuple(IBm.Bags()) == (10, 40))
check("lowest durability", IBm.Durability() == 20)
segs = list(IBm.Segments().values())
check("info segments", any("Bags 30/40" in x for x in segs) and any("Armor 20%" in x for x in segs) and any("60 ms" in x for x in segs), segs)
check("money format", "1|cffd7b74ag|r 23" in IBm.Money(12345))
ns.Settings.Set("infobar.shards", True)
check("warlock shards", any("Shards 1" in x for x in IBm.Segments().values()))
check("minimap module present", ns.Minimap is not None)
check("bags off by default", ns.Bags.enabled is False)
CHm = ns.Chat
check("short trade channel", CHm.ShortChannel("|Hchannel:channel:2|h[2. Trade - City]|h Bob: wts") == "|Hchannel:channel:2|h[T]|h Bob: wts")
check("short general channel", CHm.ShortChannel("|Hchannel:channel:1|h[1. General - Elwynn Forest]|h hi") == "|Hchannel:channel:1|h[G]|h hi")
check("unknown channel -> number", CHm.ShortChannel("|Hchannel:channel:5|h[5. MyGuildAlts]|h x") == "|Hchannel:channel:5|h[5]|h x")
check("links clickable", CHm.Linkify("see https://everlookdb.com/quest/56 now") == "see |cff4fc3f7|Haddon:RidersOfBrohan_UI:url:https://everlookdb.com/quest/56|h[https://everlookdb.com/quest/56]|h|r now")
check("plain text untouched", CHm.Linkify("no links here") == "no links here")
check("bag grid: slot 13 starts row 2", tuple(ns.Bags.Cell(13, 12, 34, 3)) == (0, -37) and tuple(ns.Bags.Cell(2, 12, 34, 3)) == (37, 0))
check("tooltip: class colour for players", list(ns.Tooltip.NameColor("player").values()) == [1, 1, 1])
lua.execute("UnitIsPlayer = function(u) return u ~= 'target' end")
check("tooltip: no colour for NPCs", ns.Tooltip.NameColor("target") is None)
lua.execute("UnitIsPlayer = function() return true end")

# ---- settings window: pages come from the schema
mods = list(ns.Config.Modules().values())
check("config pages in order", mods[:3] == ["Style", "UnitFrames", "GroupFrames"], mods)
basic = [d.path for d in ns.Config.Rows("UnitFrames", False).values()]
adv = [d.path for d in ns.Config.Rows("UnitFrames", True).values()]
check("basic page is short, advanced shows all", 0 < len(basic) < len(adv) and "unitframes.rangeAlpha" in adv and "unitframes.rangeAlpha" not in basic)
check("ui scale shown on the Look page", "general.scale" in [d.path for d in ns.Config.Rows("Style", False).values()])
lua.execute("UISpecialFrames = {} tinsert = table.insert unpack = unpack or table.unpack function InCombatLockdown() return false end")
lua.globals().SlashCmdList.ROBUI("")
check("/robui opens the window", lua.eval("ROBUI_Config ~= nil"))

# ---- AI plan preview + apply
plan = '{ id = "t1", why = "you heal in dungeons", preset = "TANK", changes = { ["general.fontSize"] = 14, ["bogus.path"] = 1 }, movers = { raid = "LEFT,30,0" } }'
lua, ns = boot(plan, "WARRIOR", pre="WOW.auraWidget = true ROBUI_DB = { version = 1, account = {}, chars = { Tester = 'Tester' }, profiles = { Tester = { preset = 'MELEE', movers = {}, deltas = { ['actionbars.enabled'] = true } } } }")
fire(lua, "ADDON_LOADED", "RidersOfBrohan_UI")
fire(lua, "PLAYER_LOGIN")
AB = ns.ActionBars
check("bars built when enabled", AB.enabled is True and len(list(AB.buttons.values())) == 60, len(list(AB.buttons.values())))
b1 = AB.bars["bar1"].buttons[1]
check("main bar paged by stance (warrior)", "[bonusbar:1] 7" in AB.bars["bar1"]._driver["page"])
check("button is a secure action button on slot 1", b1._template == "SecureActionButtonTemplate" and b1._attr["type"] == "action" and b1._attr["action"] == 1)
check("bottom left uses slots 61-72", AB.bars["bar2"].buttons[1]._attr["action"] == 61)
check("child page snippet", "(message - 1) * 12" in b1._attr["_childupdate-page"])
check("bindings redirected", lua.eval("WOW.overrides and WOW.overrides['1']") == "ROBUI_bar1Button1", lua.eval("tostring(WOW.overrides and next(WOW.overrides)) .. ' ' .. tostring(ROBUI_bar1Button1 and ROBUI_bar1Button1.GetName)"))
check("auras built with the widget", ns.Auras.containers["buffs"] is not None and ns.Movers["items"]["buffs"] is not None)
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
lua.globals().SlashCmdList.ROBUI("setup yes")
check("applied preset", ns.Settings.profile.preset == "TANK")
check("applied setting", ns.Settings.Get("general.fontSize") == 14)
check("applied mover", ns.Settings.profile.movers.raid == "LEFT,30,0")
check("no diff after apply", len(list(ns.AIBridge.Diff().values())) <= 1)  # only the skipped-unknown line remains
lua.globals().SlashCmdList.ROBUI("reset")
check("reset drops deltas", ns.Settings.Get("general.fontSize") == 12 and ns.Settings.profile.movers.raid is None)
lua.globals().SlashCmdList.ROBUI("layout healer")
check("layout command", ns.Settings.profile.preset == "HEALER")
snap = ns.AIBridge.Snapshot()
check("snapshot has screen + preset", snap.screen[1] == 2560 and snap.preset == "HEALER" and snap["class"] == "WARRIOR")

print()
# standby next to ElvUI
lua2, ns2 = boot(None, "PRIEST", "C_AddOns.IsAddOnLoaded = function(n) return n == 'ElvUI' end")
fire(lua2, "ADDON_LOADED", "RidersOfBrohan_UI")
fire(lua2, "PLAYER_LOGIN")
check("standby when ElvUI loaded", ns2.standby == "ElvUI" and ns2.UnitFrames.enabled is False and ns2.Chat.enabled is False and ns.Chat.enabled is True)
print("All UI tests passed." if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
