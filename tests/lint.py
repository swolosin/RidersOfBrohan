"""Static checks without extra tools (run: uv run --directory mcp python ../tests/lint.py).

Lua:    every addon file compiles; loading each addon (TOC order, stubbed client) creates no
        globals except the ones on its allow-list - leaked globals cause taint and clashes.
Python: every file compiles; no unused imports.
Portable (WoW runs on Windows, macOS, and Linux via Wine; macOS/Linux file systems can be
        case-sensitive): every TOC entry and every Interface\\AddOns\\<ours>\\... path in Lua names
        a file that exists with exactly that case; no two files differ only by case; shipped Python
        has no drive-letter paths (only wowpaths.py knows OS locations).
Encoding: addon .lua/.toc/.xml files are UTF-8 without a byte-order mark (a BOM hides the TOC's
        first "## Interface" line) and use LF line endings (.gitattributes keeps them that way on
        Windows checkouts); both TOCs name the same Interface number.
Exit code 1 on any finding.
"""
import ast
import contextlib
import os
import re
import sys
from pathlib import Path

from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = {
    # addon -> globals it may create (exact names or patterns)
    "RidersOfBrohan": [r"RidersOfBrohanDB", r"RidersOfBrohanCharDB", r"SLASH_RIDERSOFBROHAN\d", r"RidersOfBrohan\w*", r"BINDING_\w+", r"CG_\w+"],
    "RidersOfBrohan_Data": [r"ROBDB"],
}
problems: list[str] = []


def toc_files(addon):
    for line in Path(os.path.join(ROOT, addon, f"{addon}.toc")).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line.endswith(".lua") and \
                os.path.exists(os.path.join(ROOT, addon, line.replace("\\", os.sep))):
            yield line.replace("\\", os.sep)


def lua_checks():
    for addon, allowed in ADDONS.items():
        lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(Path(os.path.join(ROOT, "tests", "wow_stub.lua")).read_text(encoding="utf-8"))
        lua.execute("""
            CG_LINT_NEW = {}
            setmetatable(_G, { __newindex = function(t, k, v) CG_LINT_NEW[k] = true rawset(t, k, v) end })
        """)
        ns = lua.table()
        for rel in toc_files(addon):
            path = os.path.join(ROOT, addon, rel)
            src = Path(path).read_text(encoding="utf-8")
            try:
                fn = lua.execute("return function(...) " + src + "\nend")
            except Exception as e:  # noqa: BLE001
                problems.append(f"{addon}/{rel}: does not compile: {e}")
                continue
            with contextlib.suppress(Exception):  # running needs the full client; compiling + globals is the point
                fn(addon, ns)
        for name in lua.eval("CG_LINT_NEW"):
            if name == "CG_LINT_NEW" or name in ("SlashCmdList",):
                continue
            if not any(re.fullmatch(p, name) for p in allowed):
                problems.append(f"{addon}: creates global '{name}'")


def py_checks():
    for base in ("mcp/wowguide_mcp", "tools", "tests"):
        for fn in sorted(os.listdir(os.path.join(ROOT, base))):
            if not fn.endswith(".py"):
                continue
            path = os.path.join(ROOT, base, fn)
            src = Path(path).read_text(encoding="utf-8")
            try:
                tree = ast.parse(src, path)
            except SyntaxError as e:
                problems.append(f"{base}/{fn}: syntax error {e}")
                continue
            imported = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        imported[(a.asname or a.name).split(".")[0]] = node.lineno
                elif isinstance(node, ast.ImportFrom) and node.module != "__future__":
                    for a in node.names:
                        imported[a.asname or a.name] = node.lineno
            used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
                   {n.value.id for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}
            exported = set(re.findall(r"__all__\s*=\s*\[([^\]]*)\]", src))
            for name, line in imported.items():
                if name not in used and name not in str(exported) and not src.count(name) > 1:
                    problems.append(f"{base}/{fn}:{line}: unused import '{name}'")


def exact_case(base, rel):
    """True if rel (with / or \\ separators) exists under base with exactly this case."""
    cur = base
    for part in re.split(r"[\\/]", rel):
        if not part:
            continue
        try:
            names = os.listdir(cur)
        except OSError:
            return False
        if part not in names:
            return False
        cur = os.path.join(cur, part)
    return True


TEX = re.compile(r"Interface\\\\AddOns\\\\(RidersOfBrohan(?:_Data)?)\\\\([^\"']+)")
DRIVE = re.compile(r"""["'][A-Za-z]:[\\/]""")


PER_PLAYER = {"Data/Plan.lua", "Data/Companion.lua"}  # .gitignore'd, created by the installer


def portability_checks():
    for addon in ADDONS:
        base = os.path.join(ROOT, addon)
        for line in Path(os.path.join(base, f"{addon}.toc")).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and line.replace("\\", "/") not in PER_PLAYER and not exact_case(base, line):
                problems.append(f"{addon}.toc: '{line}' doesn't match a file exactly (case matters on Mac/Linux)")
        seen = {}
        for dirpath, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for n in dirs + files:
                key = os.path.join(dirpath, n).lower()
                if key in seen:
                    problems.append(f"{addon}: '{n}' and '{seen[key]}' differ only by case")
                seen[key] = n
            for fn in files:
                if not fn.endswith(".lua"):
                    continue
                src = Path(os.path.join(dirpath, fn)).read_text(encoding="utf-8")
                for m in TEX.finditer(src):
                    target, rel = m.group(1), m.group(2).replace("\\\\", "/")
                    tb = os.path.join(ROOT, target)
                    if not any(exact_case(tb, rel + ext) for ext in ("", ".tga", ".blp", ".png")):
                        problems.append(f"{addon}/{fn}: path '{m.group(0)}' doesn't match a file exactly")
        # WoW pairs SLASH_<KEY>1 with SlashCmdList.<KEY>; a mismatch silently kills the command
        lua_src = "".join(Path(os.path.join(dp, fn)).read_text(encoding="utf-8")
                          for dp, _, fs in os.walk(base) for fn in fs if fn.endswith(".lua"))
        slashes = set(re.findall(r"\bSLASH_([A-Z0-9_]+?)\d+\b", lua_src))
        handlers = set(re.findall(r"SlashCmdList\.([A-Z0-9_]+)\s*=", lua_src)) | \
            set(re.findall(r"SlashCmdList\[\"([A-Z0-9_]+)\"\]\s*=", lua_src))
        for k in slashes ^ handlers:
            problems.append(f"{addon}: slash command key '{k}' has no matching SLASH_{k}1 / SlashCmdList.{k}")
    shipped = [os.path.join("mcp", "wowguide_mcp", f) for f in os.listdir(os.path.join(ROOT, "mcp", "wowguide_mcp"))
               if f.endswith(".py") and f != "wowpaths.py"] + [os.path.join("tools", "install.py"), os.path.join("tools", "migrate_names.py")]
    for rel in shipped:
        for i, line in enumerate(Path(os.path.join(ROOT, rel)).read_text(encoding="utf-8").splitlines(), 1):
            if DRIVE.search(line) and not line.lstrip().startswith("#"):
                problems.append(f"{rel}:{i}: drive-letter path - use wowpaths instead")


def encoding_checks():
    interfaces = {}
    for addon in ADDONS:
        for dirpath, _, files in os.walk(os.path.join(ROOT, addon)):
            for fn in files:
                if not fn.endswith((".lua", ".toc", ".xml")):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), ROOT).replace(os.sep, "/")
                if rel.endswith(tuple(PER_PLAYER)):
                    continue
                raw = Path(os.path.join(dirpath, fn)).read_bytes()
                if raw.startswith(b"\xef\xbb\xbf"):
                    problems.append(f"{rel}: starts with a UTF-8 byte-order mark")
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError as e:
                    problems.append(f"{rel}: not UTF-8 ({e})")
                    continue
                if "\r" in text:
                    problems.append(f"{rel}: CRLF line endings (use LF)")
                if fn.endswith(".toc"):
                    m = re.search(r"^## Interface:\s*([\d, ]+)$", text, re.M)
                    interfaces[rel] = m and m.group(1).strip()
    if len(set(interfaces.values())) != 1 or None in interfaces.values():
        problems.append(f"TOC Interface numbers differ or are missing: {interfaces}")


lua_checks()
py_checks()
encoding_checks()
portability_checks()
for p in problems:
    print("LINT", p)
print(f"{len(problems)} finding(s)" if problems else "Lint clean.")
sys.exit(1 if problems else 0)
