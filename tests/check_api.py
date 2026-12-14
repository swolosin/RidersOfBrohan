"""Prove the addon only touches API that exists on the WoW Forever client (run by tests/run_all.py).

    uv run --directory mcp python ../tests/check_api.py

Forever is the retail engine (12.1.5) with Classic content: the old Classic globals (GetSpellInfo,
GetItemInfo, GetQuestLogTitle, GetNumSkillLines, ...) are gone, and a few more only live on as
Blizzard_Deprecated shims that Blizzard will remove. This check reads tests/data/forever_api.txt
(names dumped from the live client; refresh with tools/update_forever_api.py) and fails when:

  1. a name in .luacheckrc's read_globals is not on the client (luacheck makes sure the code only
     uses names from that list, so together they cover every global the addon reads),
  2. a read_global is a deprecated shim, or is not used anywhere (keep the list honest),
  3. the code calls a C_Namespace.Function the client doesn't have,
  4. the code listens for an event the client doesn't send (ns:On / RegisterEvent),
  5. the code reads an Enum type or Enum member the client doesn't define,
  6. the code passes too few or too many arguments to a documented function, takes more values than it
     returns, or an event handler takes more than the event carries (tests/data/forever_signatures.txt),
  7. the values of an undocumented function are taken in the wrong order (RETURNS below).

Blizzard's own Lua (FrameXML) globals aren't in the C-side dump, so each one we use is listed in
FRAMEXML below with the wow-ui-source file (branch forever) that defines it.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from lupa import lua51

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tests" / "data" / "forever_api.txt"
SIGNATURES = ROOT / "tests" / "data" / "forever_signatures.txt"
CODE_DIRS = [ROOT / "RidersOfBrohan"]
CODE_FILES = [ROOT / "RidersOfBrohan_Data" / "API.lua", ROOT / "RidersOfBrohan_Data" / "Fixes.lua"]

# Lua 5.1 plus the string/table helpers WoW adds (present on every WoW client).
LUA = {"assert", "collectgarbage", "error", "getmetatable", "ipairs", "next", "pairs", "pcall", "print", "rawequal", "rawget", "rawset", "select", "setmetatable", "tonumber", "tostring", "type", "unpack", "xpcall", "string", "table", "math", "os", "coroutine", "_G", "loadstring", "setfenv", "strtrim", "tinsert", "tremove", "wipe", "strsplit", "strjoin", "strmatch", "strfind", "format", "date", "time", "debugstack"}

# Blizzard FrameXML globals (Lua, not C), each with the file under Interface/AddOns that defines it
# on the forever branch of github.com/Gethe/wow-ui-source (checked 2026-12-12).
FRAMEXML = {
    "DEFAULT_CHAT_FRAME": "Blizzard_ChatFrameBase/Shared/ChatFrameUtil.lua",
    "SlashCmdList": "Blizzard_ChatFrameBase/Shared/SlashCommandsRegistry.lua",
    "ChatTypeInfo": "Blizzard_ChatFrameBase/Shared/ChatTypeInfoConstants.lua",
    "RAID_CLASS_COLORS": "Blizzard_SharedXML/ClassColors.lua",
    "RaidWarningUtil": "Blizzard_RaidWarning/RaidWarningUtil.lua",
    "CreateVector2D": "Blizzard_SharedXML/Vector2D.lua",
    "UiMapPoint": "Blizzard_ObjectAPI/Mainline/UiMapPoint.lua",
    "ItemLocation": "Blizzard_ObjectAPI/Mainline/ItemLocation.lua",
    "TooltipDataProcessor": "Blizzard_SharedXMLGame/Tooltip/TooltipDataHandler.lua",
    "MapCanvasDataProviderMixin": "Blizzard_MapCanvas/MapCanvas_DataProviderBase.lua",
    "GetQuestDifficultyColor": "Blizzard_FrameXMLUtil/Mainline/DifficultyUtil.lua",
    "NUM_TOTAL_EQUIPPED_BAG_SLOTS": "Blizzard_FrameXMLBase/Constants.lua",
    "Enum": "client enums (forever_api.txt [enum])",
    # client strings (Ketho/BlizzardInterfaceResources forever: Resources/GlobalStrings/enUS.lua)
    "LOOT_ITEM_SELF": "GlobalStrings", "LOOT_ITEM_SELF_MULTIPLE": "GlobalStrings",
    "LOOT_ITEM_PUSHED_SELF": "GlobalStrings", "LOOT_ITEM_PUSHED_SELF_MULTIPLE": "GlobalStrings",
    "LOOT_ITEM_CREATED_SELF": "GlobalStrings", "LOOT_ITEM_CREATED_SELF_MULTIPLE": "GlobalStrings",
}

# Functions Blizzard doesn't document, with their return values in the order Blizzard's own Forever UI
# reads them (github.com/Gethe/wow-ui-source, branch forever, build 71346). Name our variables the same
# ("_" skips one), so a wrong order shows: Classic's GetTrainerServiceInfo gave the rank second.
RETURNS = {
    "GetTrainerServiceInfo": "name kind texture level sub category",     # Blizzard_TrainerUI.lua
    "GetTrainerServiceCost": "cost isProfession",
    "GetAvailableQuestInfo": "isTrivial frequency isRepeatable isLegendary questID isImportant isMeta questInfoID",  # QuestFrame.lua
    "GetActiveTitle": "title complete",
    "GetActionInfo": "kind id subType",                                  # ActionButton.lua
    "GetMacroInfo": "name icon body",                                    # Blizzard_MacroUI.lua
    "GetNumMacros": "acct char",
    "GetRepairAllCost": "cost can",                                      # MerchantFrame.lua
    "GetInventoryItemDurability": "c m",                                 # EquipmentManager.lua
}

# Names our own code or the test stub sets up (not client API).
OURS = {"WOW", "RidersOfBrohan", "RidersOfBrohanDB", "RidersOfBrohanCharDB", "ROBDB",
        "RidersOfBrohan_RegisterDB", "SLASH_RIDERSOFBROHAN1", "SLASH_RIDERSOFBROHAN2",
        "RidersOfBrohan_OnAddonCompartmentClick"}

# Our own events, fired through ns:Fire (never registered with the client).
OWN_EVENT = re.compile(r"^CG_[A-Z_]+$")

problems: list[str] = []


def load_names() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    section = None
    for line in DATA.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            section = line.strip("[]")
            out[section] = set()
        elif section:
            out[section].add(line)
    return out


def strip_comments(src: str) -> str:
    src = re.sub(r"--\[(=*)\[.*?\]\1\]", "", src, flags=re.S)
    return re.sub(r"--[^\n]*", "", src)


def code_text() -> str:
    files = [f for d in CODE_DIRS for f in sorted(d.rglob("*.lua")) if "Data" not in f.relative_to(d).parts[:1]]
    files += sorted((ROOT / "RidersOfBrohan" / "Data").glob("*.lua"))
    files += CODE_FILES
    return "\n".join(strip_comments(f.read_text(encoding="utf-8", errors="replace")) for f in files if f.exists())


def split_args(src: str, i: int) -> tuple[list[str], int] | None:
    """The arguments of a call whose "(" is at src[i], and where it ends."""
    depth, start, out, quote = 0, i + 1, [], None
    for j in range(i, len(src)):
        c = src[j]
        if quote:
            if c == quote and src[j - 1] != "\\":
                quote = None
        elif c in "\"'":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                last = src[start:j].strip()
                return (out + [last] if last or out else []), j
        elif c == "," and depth == 1:
            out.append(src[start:j].strip())
            start = j + 1
    return None


def check_signatures(code: str) -> int:
    funcs, events = {}, {}
    for line in SIGNATURES.read_text(encoding="utf-8").splitlines():
        p = line.split()
        if line.startswith("F "):
            funcs[p[1]] = tuple(map(int, p[2:]))
        elif line.startswith("E "):
            events[p[1]] = int(p[2])
    checked = 0
    # local SB = C_SpellBook: check SB.X(...) too (names are per file, so the same alias must mean the same thing)
    alias = {}
    for a, b in re.findall(r"local (\w+) = (C_[A-Za-z]+)\s*(?:\n|$)", code):
        alias.setdefault(a, set()).add(b)
    for m in re.finditer(r"(?<![\w.:])((?:C_[A-Za-z]+|[A-Z][A-Za-z]*)(?:\.[A-Za-z]\w*)?)(\(|\s*,)", code):
        name, sep = m.group(1), m.group(2)
        space, dot, fn = name.partition(".")
        if dot and len(alias.get(space, ())) == 1:
            name = next(iter(alias[space])) + "." + fn
        if name not in funcs or code[:m.start()].endswith("function "):
            continue
        need, most, rets = funcs[name]
        if sep == "(":
            got = split_args(code, m.end() - 1)
            extra = 0
        else:  # pcall(C_X.Y, args): the function is the first argument, ok the first value
            at = code.rfind("pcall(", max(0, m.start() - 8), m.start())
            if at < 0 or code[at + 6:m.start()].strip():
                continue
            got = split_args(code, at + 5)
            extra = 1
        if not got:
            continue
        args = got[0][extra:]
        checked += 1
        open_end = bool(args) and (args[-1] == "..." or args[-1].endswith(")"))  # may stand for several
        if len(args) > most or (len(args) < need and not open_end):
            problems.append(f"code: {name}({', '.join(args)}) passes {len(args)} argument(s); Forever takes {need}-{most}")
        left = code[code.rfind("\n", 0, m.start()) + 1:m.start()]
        lhs = re.search(r"(?:local |^\s*)([\w, ]+?)\s*=\s*(?:pcall\(\s*)?$", left)
        alone = not re.match(r"\s*(,|or\b|and\b)", code[got[1] + 1:got[1] + 8])  # local a, b = F(), G()
        # pcall gives an error message where there's no value
        if lhs and alone and lhs.group(1).count(",") + 1 - extra > max(rets, extra):
            problems.append(f"code: {lhs.group(1)} = {name}(...) takes {lhs.group(1).count(',') + 1 - extra} values; Forever returns {rets}")
    for ev, params in re.findall(r"""ns:On\(\s*"([A-Z0-9_]+)"\s*,\s*function\(([^)]*)\)""", code):
        if ev in events and "..." not in params:
            checked += 1
            names = [p.strip() for p in params.split(",") if p.strip()]
            if len(names) - 1 > events[ev]:  # the first one is the event's name
                problems.append(f"code: the {ev} handler takes ({params}); the event carries {events[ev]} value(s) after its name")
    for fn, order in RETURNS.items():
        want = order.split()
        for lhs in re.findall(r"local ([\w, ]+?)\s*=\s*" + fn + r"\(", code):
            checked += 1
            for i, v in enumerate(x.strip() for x in lhs.split(",")):
                if not v.startswith("_") and (i >= len(want) or (v in want and v != want[i])):
                    problems.append(f"code: local {lhs} = {fn}(): value {i + 1} is {want[i] if i < len(want) else 'not there'}, not {v}")
    return checked


def luacheck_globals() -> tuple[list[str], list[str]]:
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    env = lua.eval("{ ipairs = ipairs, pairs = pairs, table = table }")
    chunk = lua.eval("function(src, env) local f = assert(loadstring(src, '.luacheckrc')) setfenv(f, env) f() return env end")
    env = chunk((ROOT / ".luacheckrc").read_text(encoding="utf-8"), env)
    rg = list(env["read_globals"].values()) if env["read_globals"] else []
    g = list(env["globals"].values()) if env["globals"] else []
    return [str(x) for x in rg], [str(x) for x in g]


def main() -> int:
    names = load_names()
    api, events, frames = names["api"], names["events"], names["frames"]
    enums, members, deprecated = names["enum"], names["enum_members"], names["deprecated"]
    namespaces = {n.split(".")[0] for n in api if "." in n}
    code = code_text()

    read_globals, _ = luacheck_globals()
    seen = set()
    for g in read_globals:
        if g in seen:
            problems.append(f".luacheckrc: {g} is listed twice")
        seen.add(g)
        if g in deprecated:
            problems.append(f".luacheckrc: {g} is a Blizzard_Deprecated shim (will be removed); use its replacement")
        elif not (g in api or g in frames or g in namespaces or g in LUA or g in FRAMEXML):
            problems.append(f".luacheckrc: {g} is not on the Forever client (not in the client dump, not a known FrameXML global)")
        if not re.search(r"(?<![\w.:])" + re.escape(g) + r"\b", code):
            problems.append(f".luacheckrc: {g} is never used; remove it")

    for ns_name, fn in sorted(set(re.findall(r"(?<![\w.])(C_[A-Za-z]+)\.([A-Za-z_][A-Za-z0-9_]*)", code))):
        full = f"{ns_name}.{fn}"
        if full in deprecated:
            problems.append(f"code: {full} is a deprecated shim")
        elif full not in api:
            problems.append(f"code: {full} is not on the Forever client")

    used_events = set(re.findall(r"""(?:ns:On|RegisterEvent|RegisterUnitEvent)\(\s*["']([A-Z0-9_]+)["']""", code))
    # events registered in a loop: for _, e in ipairs({ "A", "B" }) do ns:On(e, ...)
    for block in re.findall(r"ipairs\(\{([^}]*)\}\)\s*do\s*(?:ns|self|f|frame):(?:On|RegisterEvent)\(", code):
        used_events |= set(re.findall(r"""["']([A-Z0-9_]+)["']""", block))
    for ev in sorted(used_events):
        if not OWN_EVENT.match(ev) and ev not in events:
            problems.append(f"code: event {ev} doesn't exist on the Forever client")

    for t, m in sorted(set(re.findall(r"\bEnum\.([A-Za-z0-9_]+)(?:\.([A-Za-z0-9_]+))?", code))):
        if t not in enums:
            problems.append(f"code: Enum.{t} doesn't exist on the Forever client")
        elif m and f"{t}.{m}" not in members:
            problems.append(f"code: Enum.{t}.{m} doesn't exist on the Forever client")

    checked = check_signatures(code)

    # The test stub may only fake what the real client has, or a test could pass on a removed API.
    stub = strip_comments((ROOT / "tests" / "wow_stub.lua").read_text(encoding="utf-8"))
    defined = set(re.findall(r"^function ([A-Za-z_][A-Za-z0-9_]*)\b", stub, re.M))
    defined |= set(re.findall(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=", stub, re.M))
    for g in sorted(defined):
        if g in deprecated:
            problems.append(f"tests/wow_stub.lua: {g} is a deprecated shim; stub its replacement")
        elif not (g in api or g in frames or g in namespaces or g in LUA or g in FRAMEXML or g in OURS):
            problems.append(f"tests/wow_stub.lua: {g} is not on the Forever client")
    tables = re.findall(r"^(C_[A-Za-z]+)\s*=\s*\{\n(.*?)^\}", stub, re.M | re.S)
    tables += re.findall(r"^(C_[A-Za-z]+)\s*=\s*\{([^\n]*)\}\s*$", stub, re.M)
    for ns_name, body in tables:
        for fn in re.findall(r"(?:^\s+|\{\s*|,\s*)([A-Za-z]+)\s*=\s*function", body, re.M):
            if f"{ns_name}.{fn}" not in api:
                problems.append(f"tests/wow_stub.lua: {ns_name}.{fn} is not on the Forever client")
    for ns_name, fn in re.findall(r"^(C_[A-Za-z]+)\.([A-Za-z]+)\s*=", stub, re.M):
        if f"{ns_name}.{fn}" not in api:
            problems.append(f"tests/wow_stub.lua: {ns_name}.{fn} is not on the Forever client")

    build = re.search(r"build ([\d.]+)", DATA.read_text(encoding="utf-8").splitlines()[0])
    for p in problems:
        print("API  " + p)
    print(f"{len(read_globals)} read_globals, {len(used_events)} events, {checked} calls and handlers checked against the Forever client"
          f" (build {build.group(1) if build else '?'})")
    print("API check passed." if not problems else f"{len(problems)} API problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
