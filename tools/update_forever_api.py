"""Refresh tests/data/forever_api.txt: the names that exist on the WoW Forever client.

    uv run --directory mcp python ../tools/update_forever_api.py

tests/check_api.py reads that file (offline) to prove every global, C_ function, event and Enum
the addon touches exists on Forever, and that none of them is a Blizzard_Deprecated shim.

Sources (both dumped or mirrored from the live Forever client):
  * Ketho/BlizzardInterfaceResources, branch "forever": GlobalAPI.lua (every C-side function the
    client exposes), Events.lua, Frames.lua (named global frames), LuaEnum.lua.
  * Gethe/wow-ui-source, branch "forever": Blizzard's own API docs (Blizzard_APIDocumentationGenerated),
    which are newer than the dump and give every documented function's and event's parameters. They go to
    tests/data/forever_signatures.txt: "F name required max returns" and "E EVENT payload".
  * The same repo's Blizzard_Deprecated* files. Everything they define
    is a compatibility shim that only exists while the loadDeprecationFallbacks CVar is on, and
    Blizzard says it "will be removed in the future", so the addon must not call any of it.

Only names are stored (one per line), no code. Enum members are stored only for the Enum types
the addon uses, to keep the file small.
"""
from __future__ import annotations

import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lupa import lua51

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests" / "data" / "forever_api.txt"
SIG = ROOT / "tests" / "data" / "forever_signatures.txt"
KETHO = "https://raw.githubusercontent.com/Ketho/BlizzardInterfaceResources/forever/"
UISRC = "https://raw.githubusercontent.com/Gethe/wow-ui-source/forever/Interface/AddOns/"
DEPRECATED = [
    "Blizzard_DeprecatedActionBar/Deprecated_ActionBar.lua",
    "Blizzard_DeprecatedAuraFilters/Deprecated_AuraFilters.lua",
    "Blizzard_DeprecatedAutoComplete/Deprecated_AutoComplete.lua",
    "Blizzard_DeprecatedBattleNet/Deprecated_BattleNet.lua",
    "Blizzard_DeprecatedChatInfo/Deprecated_ChatFrame.lua",
    "Blizzard_DeprecatedChatInfo/Deprecated_ChatInfo.lua",
    "Blizzard_DeprecatedCombatLog/Deprecated_CombatLog.lua",
    "Blizzard_DeprecatedGuildScript/Deprecated_GuildScript.lua",
    "Blizzard_DeprecatedInstanceEncounter/Deprecated_InstanceEncounter.lua",
    "Blizzard_DeprecatedPartyInfo/Deprecated_PartyInfo.lua",
    "Blizzard_DeprecatedRaidWarning/Deprecated_RaidWarning.lua",
    "Blizzard_DeprecatedSpecialization/Deprecated_Specialization_Vanilla.lua",
    "Blizzard_DeprecatedSpecialization/Deprecated_TalentConsts.lua",
    "Blizzard_DeprecatedSpellBook/Deprecated_SpellBook.lua",
    "Blizzard_DeprecatedSpellScript/Deprecated_SpellScript.lua",
    "Blizzard_DeprecatedTransmog/Deprecated_Transmog.lua",
    "Blizzard_DeprecatedUnitScript/Deprecated_UnitScript.lua",
    "Blizzard_Deprecated/Mainline/Deprecated_12_0_1.lua",
    "Blizzard_Deprecated/Mainline/Deprecated_12_0_5.lua",
    "Blizzard_Deprecated/Mainline/Deprecated_12_0_7.lua",
    "Blizzard_Deprecated/Mainline/Deprecated_12_1_0.lua",
    "Blizzard_Deprecated/Shared/Deprecated_12_1_0.lua",
]
DOCS = "Blizzard_APIDocumentationGenerated/"
ADDON_DIRS = ["RidersOfBrohan", "RidersOfBrohan_Data"]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "RidersOfBrohan-api-refresh"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def quoted(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


def used_enum_types() -> set[str]:
    used = set()
    for d in ADDON_DIRS:
        for f in (ROOT / d).rglob("*.lua"):
            used.update(re.findall(r"\bEnum\.([A-Za-z0-9_]+)", f.read_text(encoding="utf-8", errors="replace")))
    return used


def signatures() -> tuple[dict[str, tuple[int, int, int]], dict[str, int]]:
    """Parameters of every function and event in Blizzard's API docs. The docs are Lua tables, run in an
    empty environment: they can only call AddDocumentationTable."""
    toc = fetch(UISRC + DOCS + "Blizzard_APIDocumentationGenerated.toc")
    files = [ln.strip() for ln in toc.splitlines() if ln.strip().endswith("Documentation.lua")]
    with ThreadPoolExecutor(12) as pool:
        texts = list(pool.map(lambda f: fetch(UISRC + DOCS + f), files))
    lua = lua51.LuaRuntime(unpack_returned_tuples=True, register_eval=False)
    run = lua.eval("""function(src, name)
        local got, any = {}, nil
        local zero = function() return 0 end
        any = setmetatable({}, { __index = function() return any end, __add = zero, __sub = zero, __mul = zero, __div = zero, __unm = zero })
        local env = { Enum = any, Constants = any, APIDocumentation = { AddDocumentationTable = function(_, t) got[#got + 1] = t end } }
        local f = assert(loadstring(src, name)) setfenv(f, env) f()
        return got end""")
    n = lambda t: len(list(t.values())) if t else 0  # noqa: E731
    funcs, events = {}, {}
    for f, src in zip(files, texts, strict=True):
        for t in run(src, f).values():
            space = t["Namespace"] + "." if t["Namespace"] else ""
            for fn in (t["Functions"].values() if t["Functions"] else []):
                if t["Type"] != "System":  # methods of a frame or object, not a global function
                    continue
                args = list(fn["Arguments"].values()) if fn["Arguments"] else []
                need = max([i for i, a in enumerate(args, 1) if not a["Nilable"] and a["Default"] is None], default=0)
                funcs[space + fn["Name"]] = (need, len(args), n(fn["Returns"]))
            for ev in (t["Events"].values() if t["Events"] else []):
                events[ev["LiteralName"]] = n(ev["Payload"])
    return funcs, events


def main() -> int:
    api = quoted(fetch(KETHO + "Resources/GlobalAPI.lua"))
    events = quoted(fetch(KETHO + "Resources/Events.lua"))
    frames = quoted(fetch(KETHO + "Resources/Frames.lua"))
    enum_src = fetch(KETHO + "Resources/LuaEnum.lua")
    build = re.search(r'GetBuildInfo\(\) => "([^"]+)", "(\d+)"', fetch(KETHO + "README.md"))
    build_s = f"{build.group(1)}.{build.group(2)}" if build else "unknown"

    enum_types = re.findall(r"\n\t([A-Za-z0-9_]+) = \{", enum_src)
    members = []
    for t in sorted(used_enum_types() & set(enum_types)):
        body = re.search(r"\n\t" + t + r" = \{(.*?)\n\t\}", enum_src, re.S)
        for m in re.findall(r"\n\t\t([A-Za-z0-9_]+) = ", body.group(1) if body else ""):
            members.append(f"{t}.{m}")

    funcs, doc_events = signatures()
    ui_build = fetch(UISRC.replace("Interface/AddOns/", "version.txt")).strip()
    api += funcs
    events += doc_events
    SIG.write_text("\n".join([
        f"# WoW Forever API parameters, build {ui_build}, from Blizzard's own API docs. Generated by tools/update_forever_api.py; do not edit.",
        "# F function required-arguments all-arguments return-values | E event payload-values",
        *(f"F {k} {a} {b} {c}" for k, (a, b, c) in sorted(funcs.items())),
        *(f"E {k} {v}" for k, v in sorted(doc_events.items()))]) + "\n", encoding="utf-8", newline="\n")

    deprecated = set()
    for p in DEPRECATED:
        try:
            src = fetch(UISRC + p)
        except Exception as e:  # noqa: BLE001 - a file Blizzard dropped is fine; the rest still count
            print(f"skip {p}: {e}")
            continue
        for m in re.finditer(r"^(?:function\s+([A-Za-z_][A-Za-z0-9_.]*)|([A-Za-z_][A-Za-z0-9_]*)\s*=)", src, re.M):
            deprecated.add(m.group(1) or m.group(2))
    deprecated -= {"local"}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# WoW Forever client names, build {ui_build} (docs) and {build_s} (dump). Generated by tools/update_forever_api.py; do not edit.",
        "# Sources: Ketho/BlizzardInterfaceResources (branch forever) and Gethe/wow-ui-source (branch forever).",
    ]
    for section, names in (("api", api), ("events", events), ("frames", frames), ("enum", enum_types),
                           ("enum_members", members), ("deprecated", deprecated)):
        lines.append(f"[{section}]")
        lines.extend(sorted(set(names)))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {SIG.relative_to(ROOT)}: build {ui_build}, {len(funcs)} functions, {len(doc_events)} events")
    print(f"wrote {OUT.relative_to(ROOT)}: build {build_s}, {len(set(api))} functions, {len(set(events))} events, "
          f"{len(set(frames))} frames, {len(set(enum_types))} enums ({len(members)} members kept), {len(deprecated)} deprecated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
