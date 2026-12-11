"""Static checks without extra tools (run: uv run --directory mcp python ../tests/lint.py).

Lua:    every addon file compiles; loading each addon (TOC order, stubbed client) creates no
        globals except the ones on its allow-list - leaked globals cause taint and clashes.
Python: every file compiles; no unused imports.
Exit code 1 on any finding.
"""
import ast
import os
import re
import sys

from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = {
    # addon -> globals it may create (exact names or patterns)
    "RidersOfBrohan": [r"RidersOfBrohanDB", r"RidersOfBrohanCharDB", r"SLASH_RIDERSOFBROHAN\d", r"RidersOfBrohan\w*", r"BINDING_\w+", r"CG_\w+"],
    "RidersOfBrohan_Data": [r"ROBDB"],
    "RidersOfBrohan_UI": [r"ROBUI", r"ROBUI_\w+", r"SLASH_CGUI\d", r"BINDING_\w+"],
}
problems: list[str] = []


def toc_files(addon):
    for line in open(os.path.join(ROOT, addon, f"{addon}.toc"), encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and line.endswith(".lua"):
            yield line.replace("\\", os.sep)


def lua_checks():
    for addon, allowed in ADDONS.items():
        lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        lua.execute(open(os.path.join(ROOT, "tests", "wow_stub.lua"), encoding="utf-8").read())
        lua.execute("""
            CG_LINT_NEW = {}
            setmetatable(_G, { __newindex = function(t, k, v) CG_LINT_NEW[k] = true rawset(t, k, v) end })
        """)
        ns = lua.table()
        for rel in toc_files(addon):
            path = os.path.join(ROOT, addon, rel)
            src = open(path, encoding="utf-8").read()
            try:
                fn = lua.execute("return function(...) " + src + "\nend")
            except Exception as e:  # noqa: BLE001
                problems.append(f"{addon}/{rel}: does not compile: {e}")
                continue
            try:
                fn(addon, ns)
            except Exception:  # noqa: BLE001 - runtime needs the full client; compile + globals is the point
                pass
        for name in lua.eval("CG_LINT_NEW").keys():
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
            src = open(path, encoding="utf-8").read()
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


lua_checks()
py_checks()
for p in problems:
    print("LINT", p)
print(f"{len(problems)} finding(s)" if problems else "Lint clean.")
sys.exit(1 if problems else 0)
