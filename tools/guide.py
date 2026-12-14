"""The guide's tools from a command line, for AI apps that can run commands but can't connect to the
MCP server on this computer (Grok Bot's "Execution on this computer", for example).

    "Guide Tool.cmd"                                  list the tools
    "Guide Tool.cmd" help set_plan                    one tool's instructions
    "Guide Tool.cmd" answer_context                   the player's level, zone, quests and what's near
    "Guide Tool.cmd" lookup "query=linen cloth"       arguments as name=value (JSON values work: limit=3)
    "Guide Tool.cmd" set_plan @plan.json              or all arguments from a JSON file

Same tools and rules as the MCP server. Needs no keys; the character is as of the last /rob sync.
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp"))
from wowguide_mcp import server


def arguments(words: list[str]) -> dict:
    out: dict = {}
    for w in words:
        if w.startswith("@"):
            out.update(json.loads(Path(w[1:]).read_text(encoding="utf-8-sig")))
            continue
        name, eq, value = w.partition("=")
        if not eq:
            raise SystemExit(f"{w!r}: write arguments as name=value")
        try:
            out[name] = json.loads(value)
        except ValueError:
            out[name] = value
    return out


def main(argv: list[str]) -> int:
    tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
    if not argv or argv == ["help"]:
        print(__doc__)
        for t in tools.values():
            print(f"{t.name}: {(t.description or '').strip().splitlines()[0]}")
        return 0
    name = argv[1] if argv[0] == "help" else argv[0]
    if name not in tools:
        print(f"No tool called {name!r}. Run without arguments for the list.")
        return 1
    if argv[0] == "help":
        props = tools[name].inputSchema.get("properties", {})
        print(tools[name].description, "\n\nArguments:", ", ".join(props) or "none")
        return 0
    try:
        got = getattr(server, name)(**arguments(argv[1:]))
    except (TypeError, ValueError, RuntimeError, OSError) as e:
        print(f"{name}: {e}")
        return 1
    print(got if isinstance(got, str) else json.dumps(got, ensure_ascii=False, default=str, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
