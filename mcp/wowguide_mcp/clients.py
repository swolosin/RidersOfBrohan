"""AI apps that can use the wow-forever-guide MCP server, and how to connect each one.

One table, CLIENTS, says for every supported app: who makes it, how you sign in (subscription first), which
systems it runs on, and where its MCP settings live on Windows, macOS and Linux. Sources are the vendors'
own docs (links in docs/research/2026-12-12_ai_connections.md); re-check them when an app changes.

The installer (tools/install.py --connect) uses this to add our server to the apps it finds, and
system_info shows which apps are connected, so a connected AI can explain or fix the setup itself.

Rules for writing someone's settings file:
  * change only our own entry ("wow-forever-guide"); keep everything else exactly as it was
  * keep a time-stamped .bak-<time> copy before every change (the newest few are kept)
  * write a temp file next to it and swap it in, so a crash never leaves half a file
  * never write a file we can't parse (a broken file is reported, not overwritten)
  * apps that ship a CLI for this (Claude Code) are changed through that CLI, not by editing its files
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

if __package__:
    from . import wowpaths
else:  # loaded by path from tools/install.py, which puts this folder on sys.path (standard library only)
    import wowpaths

NAME = "wow-forever-guide"
MCP_DIR = Path(__file__).resolve().parents[1]          # the folder with pyproject.toml
SKILLS = MCP_DIR.parent / "skills"                     # skills/<name>/SKILL.md (Agent Skills format)
SKILL_MARK = "RidersOfBrohan"                          # in every SKILL.md we ship: a folder without it isn't ours


def installer(args: str = "") -> str:
    """How to run the installer on this computer (the launchers pass their arguments through and
    bring a new enough Python via uv; a system python3 on macOS can be too old)."""
    exe = {"windows": "Install.cmd", "mac": "./Install.command", "linux": "./install.sh"}[wowpaths.system()]
    return f"{exe} {args}".strip()


def server_command() -> tuple[str, list[str]]:
    """The command every app runs. Desktop apps don't see the shell's PATH (macOS above all),
    so uv is given by its full path when we can find it."""
    uv = shutil.which("uv") or next((str(p) for p in _uv_guesses() if p.exists()), None)
    return uv or "uv", ["run", "--quiet", "--directory", str(MCP_DIR), "wow-forever-guide-mcp"]


def _uv_guesses() -> list[Path]:
    home = Path.home()
    exe = "uv.exe" if wowpaths.system() == "windows" else "uv"
    return [home / ".local" / "bin" / exe, home / ".cargo" / "bin" / exe,
            Path("/opt/homebrew/bin/uv"), Path("/usr/local/bin/uv")]


def _env() -> dict[str, str]:
    """Pass along a WoW folder or plan file the player set by hand; nothing else (no keys, no tokens)."""
    return {k: os.environ[k] for k in ("WOW_FOREVER_DIR", "CG_PLAN_FILE") if os.environ.get(k)}


def _expand(raw: str | None) -> Path | None:
    """"~", $CODEX_HOME / $COPILOT_HOME (with the apps' own defaults) and Windows-style %VAR%."""
    if not raw:
        return None
    for var, default in (("CODEX_HOME", "~/.codex"), ("COPILOT_HOME", "~/.copilot")):
        raw = raw.replace("$" + var, os.environ.get(var) or default)
    raw = re.sub(r"%(\w+)%", lambda m: os.environ.get(m[1], m[0]), raw)
    return Path(os.path.expanduser(raw))


@dataclass
class Client:
    id: str
    name: str
    vendor: str
    sign_in: str                      # how the app is paid for; subscription sign-in wherever the vendor offers it
    systems: tuple[str, ...]          # windows / mac / linux
    kind: str                         # json | toml | cli
    paths: dict[str, str] = field(default_factory=dict)   # system -> path ("~" and %VAR% expanded)
    entry: str = "plain"              # json entry shape: plain | typed | copilot | gemini
    exe: str | None = None            # its command-line program, if it has one
    covers: str = ""                  # other apps that share these settings
    note: str = ""
    skills: str | None = None         # where the app reads personal skills (SKILL.md folders), if it does

    def path(self) -> Path | None:
        return _expand(self.paths.get(wowpaths.system()))

    def skills_dir(self) -> Path | None:
        return _expand(self.skills)

    def installed(self) -> bool:
        if wowpaths.system() not in self.systems:
            return False
        if self.exe and shutil.which(self.exe):
            return True
        p = self.path()
        return bool(p and p.parent.is_dir())


ALL = ("windows", "mac", "linux")

CLIENTS: list[Client] = [
    Client("claude-desktop", "Claude Desktop", "Anthropic", "Claude account (Free, Pro, Max, Team)",
           ALL, "json",
           {"windows": "%APPDATA%/Claude/claude_desktop_config.json",
            "mac": "~/Library/Application Support/Claude/claude_desktop_config.json",
            "linux": "~/.config/Claude/claude_desktop_config.json"},
           note="Quit and reopen Claude Desktop after connecting."),
    Client("claude-code", "Claude Code", "Anthropic", "Claude subscription (Pro, Max, Team) or Console key",
           ALL, "cli", exe="claude",
           covers="the Claude Code VS Code / JetBrains extensions", skills="~/.claude/skills"),
    Client("codex", "ChatGPT desktop app / Codex", "OpenAI", "Sign in with ChatGPT (your ChatGPT plan)",
           ALL, "toml",
           dict.fromkeys(ALL, "$CODEX_HOME/config.toml"), exe="codex",
           covers="the ChatGPT desktop app, Codex CLI and the Codex IDE extension (one shared settings file)",
           note="ChatGPT on the web can't reach programs on your computer; use the desktop app or Codex.",
           skills="~/.agents/skills"),
    Client("gemini", "Gemini CLI", "Google", "Sign in with Google (free tier, Google AI Pro / Ultra)",
           ALL, "json",
           dict.fromkeys(ALL, "~/.gemini/settings.json"), entry="gemini", exe="gemini", skills="~/.gemini/skills"),
    Client("grok", "Grok Build", "xAI", "Sign in with your Grok subscription",
           ALL, "toml",
           dict.fromkeys(ALL, "~/.grok/config.toml"), exe="grok",
           covers="the Grok Build terminal app"),
    Client("cursor", "Cursor / Grok Build agents window", "Cursor (xAI)", "Cursor or Grok subscription",
           ALL, "json",
           dict.fromkeys(ALL, "~/.cursor/mcp.json"), entry="typed", skills="~/.cursor/skills"),
    Client("copilot", "GitHub Copilot CLI", "GitHub / Microsoft", "GitHub Copilot plan",
           ALL, "json",
           dict.fromkeys(ALL, "$COPILOT_HOME/mcp-config.json"), entry="copilot",
           exe="copilot", skills="$COPILOT_HOME/skills",
           note="Copilot Chat in VS Code doesn't read this file: it has its own mcp.json (SETUP.md)."),
    Client("lmstudio", "LM Studio", "LM Studio", "free, models run on your computer",
           ALL, "json",
           {"windows": "%USERPROFILE%/.lmstudio/mcp.json", "mac": "~/.lmstudio/mcp.json",
            "linux": "~/.lmstudio/mcp.json"}, exe="lms",
           note="Pick a model that supports tool use; small models write weaker plans."),
]
BY_ID = {c.id: c for c in CLIENTS}


def entry(c: Client) -> dict:
    cmd, args = server_command()
    e: dict = {"command": cmd, "args": args}
    if c.entry in ("typed", "copilot"):
        e = {"type": "stdio", **e}
    if _env():
        e["env"] = _env()
    if c.entry == "copilot":
        e["tools"] = ["*"]
    if c.entry == "gemini":
        # Skip Gemini's per-call confirmation for OUR tools only: they read game data and write the addon's
        # plan files, nothing else. Without it a background run (-p) can't call them at all.
        e["trust"] = True
    return e


def toml_block(c: Client | None = None) -> str:
    cmd, args = server_command()
    lines = [f"[mcp_servers.{NAME}]", f"command = {json.dumps(cmd)}", f"args = {json.dumps(args)}",
             "startup_timeout_sec = 60"]   # the first start installs the Python packages
    env = _env()
    if env:
        lines.append("env = { " + ", ".join(f"{k} = {json.dumps(v)}" for k, v in env.items()) + " }")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ status
CONNECTED = ("connected", "out of date")   # both have our entry; "out of date" runs an old folder or a bare "uv"


def wanted(c: Client) -> dict:
    """Our entry exactly as connect() would write it now (parsed, for comparing)."""
    return entry(c) if c.kind == "json" else tomllib.loads(toml_block(c))["mcp_servers"][NAME]


def status(c: Client) -> str:
    """connected | out of date | not connected | not installed | broken settings file | unknown

    "out of date" = our entry is there but differs from what we'd write now (the folder moved, an
    old "uv" without its full path, an older entry shape): run --connect again to fix it."""
    if not c.installed():
        return "not installed"
    if c.kind == "cli":
        r = _run([c.exe, "mcp", "get", NAME])
        if r is None:
            return "unknown"
        if r.returncode != 0:
            return "not connected"
        cmd, args = server_command()   # `claude mcp get` prints Command: and Args: lines
        return "connected" if cmd in r.stdout and str(MCP_DIR) in r.stdout else "out of date"
    p = c.path()
    if not p or not p.exists():
        return "not connected"
    try:
        data = _read(c, p)
    except ValueError:
        return "broken settings file"
    table = data.get("mcp_servers" if c.kind == "toml" else "mcpServers")
    if not isinstance(table, dict) or NAME not in table:
        return "not connected"
    return "connected" if same_entry(table[NAME], wanted(c)) else "out of date"


def same_entry(have, want) -> bool:
    """Does a stored entry start the same server as the one we'd write now? Only the command and its
    arguments count: keys an app adds (e.g. "disabled": false) and env differences don't make an
    entry stale. A stored command counts when it is the same program by another full path (a
    different PATH in this process); a bare name where we'd write a full path doesn't (apps started
    from the desktop often lack the user's PATH)."""
    if not (isinstance(have, dict) and isinstance(want, dict)):
        return have == want
    if list(have.get("args") or []) != list(want.get("args") or []):
        return False
    hc, wc = have.get("command"), want.get("command")
    if hc == wc:
        return True
    if not (isinstance(hc, str) and isinstance(wc, str)) or not os.path.isabs(hc):
        return False
    return os.path.isfile(hc) and Path(hc).stem.lower() == Path(wc).stem.lower()


def overview() -> list[dict]:
    return [{"app": c.name, "id": c.id, "vendor": c.vendor, "sign_in": c.sign_in, "status": status(c),
             "settings": str(c.path()) if c.path() else ("managed by `claude mcp`" if c.kind == "cli" else None),
             **({"covers": c.covers} if c.covers else {}),
             **({"skill": "installed" if all(_ours(c.skills_dir() / s.name) for s in our_skills()) else "not installed"}
                if c.skills_dir() and our_skills() else {})}
            for c in CLIENTS if wowpaths.system() in c.systems]


# ------------------------------------------------------------------ connect / disconnect
def connect(c: Client) -> str:
    """Add our server to one app, and our skill file where the app reads skills. One line for the player."""
    msg = _connect_cli(c) if c.kind == "cli" else _connect_file(c)
    if msg.startswith((f"{c.name}: connected", f"{c.name}: already connected")):
        extra = install_skills(c)
        if extra:
            msg += " " + extra
    return msg


def _connect_file(c: Client) -> str:
    p = c.path()
    if p is None:
        return f"{c.name}: not available on this system"
    p.parent.mkdir(parents=True, exist_ok=True)
    old = _text(p) if p.exists() else ""
    try:
        data = _read(c, p) if old.strip() else {}
    except ValueError as e:
        return f"{c.name}: left {p} alone - it isn't valid {c.kind.upper()} ({e}). Fix or delete it, then run again."
    if c.kind == "json":
        if not isinstance(data.get("mcpServers", {}), dict):
            return f"{c.name}: left {p} alone - its \"mcpServers\" isn't an object. Fix it, then run again."
        data.setdefault("mcpServers", {})[NAME] = entry(c)
        new = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    else:
        new = _toml_without_ours(old).rstrip() + ("\n\n" if old.strip() else "") + toml_block(c)
        try:
            tomllib.loads(new)   # never write a file the app can't read
        except tomllib.TOMLDecodeError:
            return (f"{c.name}: left {p} alone - it defines {NAME} in a way we can't safely replace. "
                    f"Remove that entry by hand, then run again.")
    if new == old:
        return f"{c.name}: already connected"
    _backup(p)
    _write(p, new)
    return f"{c.name}: connected ({p}).{' ' + c.note if c.note else ''}"


def disconnect(c: Client) -> str:
    msg = _disconnect(c)
    gone = remove_skills(c)
    return (msg.rstrip(".") + f". {gone}") if gone else msg


def _disconnect(c: Client) -> str:
    if c.kind == "cli":
        r = _run([c.exe, "mcp", "remove", "--scope", "user", NAME])
        return f"{c.name}: {'removed' if r and r.returncode == 0 else 'nothing to remove'}"
    p = c.path()
    if not p or not p.exists():
        return f"{c.name}: nothing to remove"
    old = _text(p)
    try:
        data = _read(c, p)
    except ValueError:
        return f"{c.name}: left {p} alone - it isn't valid {c.kind.upper()}"
    if c.kind == "json":
        if not isinstance(data.get("mcpServers"), dict) or NAME not in data["mcpServers"]:
            return f"{c.name}: nothing to remove"
        del data["mcpServers"][NAME]
        new = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    else:
        new = _toml_without_ours(old)
        if new == old:
            return f"{c.name}: nothing to remove"
    _backup(p)
    _write(p, new)
    return f"{c.name}: removed"


def _connect_cli(c: Client) -> str:
    cmd, args = server_command()
    _run([c.exe, "mcp", "remove", "--scope", "user", NAME])        # replace an older entry, if any
    env = [x for k, v in _env().items() for x in ("--env", f"{k}={v}")]
    r = _run([c.exe, "mcp", "add", "--scope", "user", "--transport", "stdio", *env, NAME, "--", cmd, *args])
    if r is None:
        return f"{c.name}: couldn't run '{c.exe}'"
    if r.returncode != 0:
        return f"{c.name}: '{c.exe} mcp add' failed: {(r.stderr or r.stdout).strip()[-200:]}"
    return f"{c.name}: connected (user scope, every project)."


# ------------------------------------------------------------------ skills (Agent Skills: <dir>/<name>/SKILL.md)
def our_skills() -> list[Path]:
    return sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").is_file()) if SKILLS.is_dir() else []


def _ours(folder: Path) -> bool:
    try:
        return SKILL_MARK in (folder / "SKILL.md").read_text(encoding="utf-8")
    except OSError:
        return False


def install_skills(c: Client) -> str:
    """Copy our skill folders into the app's skills folder. A folder of the same name that isn't ours is
    left alone. Returns a short note, or "" when the app has no skills folder."""
    root = c.skills_dir()
    if root is None or not our_skills():
        return ""
    added, kept = [], []
    for src in our_skills():
        dst = root / src.name
        if dst.exists() and not _ours(dst):
            kept.append(str(dst))
            continue
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        added.append(src.name)
    out = f"Skill {', '.join(added)} added ({root})." if added else ""
    if kept:
        out += f" Left {', '.join(kept)} alone: it isn't ours."
    return out.strip()


def remove_skills(c: Client) -> str:
    root = c.skills_dir()
    gone = []
    for src in our_skills():
        dst = (root / src.name) if root else None
        if dst and dst.is_dir() and _ours(dst):
            shutil.rmtree(dst)
            gone.append(src.name)
    return f"Skill {', '.join(gone)} removed." if gone else ""


def skill_zip(out: Path) -> Path:
    """One zip per the Claude apps' "upload a skill" button (Claude Desktop and claude.ai: Settings >
    Capabilities > Skills; UNCONFIRMED menu path). The zip holds the skill folder."""
    import zipfile
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for src in our_skills():
            for f in sorted(src.rglob("*")):
                if f.is_file():
                    z.write(f, f"{src.name}/{f.relative_to(src).as_posix()}")
    return out


def manual_steps(c: Client) -> str:
    """What to paste, for people who'd rather do it by hand (also printed by the installer)."""
    cmd, args = server_command()
    if c.kind == "cli":
        quoted = " ".join(f'"{a}"' if " " in a else a for a in [cmd, *args])
        return f"{c.exe} mcp add --scope user --transport stdio {NAME} -- {quoted}"
    where = c.path()
    if c.kind == "toml":
        return f"Add to {where}:\n{toml_block(c)}"
    return f"Add to {where} (inside \"mcpServers\"):\n" + json.dumps({NAME: entry(c)}, indent=2)


# ------------------------------------------------------------------ helpers
def _text(p: Path) -> str:
    """A settings file's text; a byte-order mark (Notepad adds one) is dropped."""
    return p.read_text(encoding="utf-8-sig")


def _read(c: Client, p: Path) -> dict:
    text = _text(p)
    if not text.strip():
        return {}
    try:
        data = json.loads(text) if c.kind == "json" else tomllib.loads(text)
    except (json.JSONDecodeError, tomllib.TOMLDecodeError) as e:
        raise ValueError(str(e).splitlines()[0]) from None
    if not isinstance(data, dict):
        raise ValueError("top level isn't an object")
    return data


_OUR_TABLE = re.compile(r'^\[\s*mcp_servers\.(?:"?)' + re.escape(NAME) + r'(?:"?)(?:\.[^\]]*)?\s*\]\s*$')
_ANY_TABLE = re.compile(r"^\s*\[")


def _toml_without_ours(text: str) -> str:
    """The TOML text minus our [mcp_servers.wow-forever-guide] table and its sub-tables (env etc.)."""
    out, skipping = [], False
    for line in text.splitlines(keepends=True):
        if _ANY_TABLE.match(line):
            skipping = bool(_OUR_TABLE.match(line.strip()))
        if not skipping:
            out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "".join(out))


KEEP_BACKUPS = 5


def _backup(p: Path) -> Path | None:
    """Copy the file to <name>.bak-<time> before a change and keep the newest KEEP_BACKUPS of them."""
    if not p.is_file() or not p.stat().st_size:
        return None
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak, n = p.with_name(f"{p.name}.bak-{stamp}"), 1
    while bak.exists():
        n += 1
        bak = p.with_name(f"{p.name}.bak-{stamp}-{n}")
    shutil.copyfile(p, bak)
    old = sorted(p.parent.glob(f"{glob.escape(p.name)}.bak-*"))   # names sort by time
    for f in old[:-KEEP_BACKUPS]:
        f.unlink(missing_ok=True)
    return bak


def _write(p: Path, text: str) -> None:
    """Write next to the file and swap it in: the app never sees half a settings file.
    A symlinked settings file (dotfiles managers) is written through: the swap happens at the
    link's target, so the link stays a link."""
    p = Path(os.path.realpath(p))
    fd, tmp = tempfile.mkstemp(prefix=f".{p.name}.", suffix=".tmp", dir=p.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if p.exists():
            shutil.copymode(p, tmp)
        os.replace(tmp, p)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _run(cmd: list[str]) -> subprocess.CompletedProcess | None:
    exe = shutil.which(cmd[0]) if cmd and cmd[0] else None
    if not exe:
        return None
    try:
        return subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
