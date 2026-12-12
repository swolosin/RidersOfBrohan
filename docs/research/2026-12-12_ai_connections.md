# Connecting AI apps (2026-12-12)

How each AI app connects to our MCP server on Windows, macOS and Linux, signed in with the
player's normal subscription wherever the vendor allows it. Code: `mcp/wowguide_mcp/clients.py`
(the table below as data), `tools/install.py --ai / --connect / --disconnect`, and the companion
backends in `mcp/wowguide_mcp/companion.py`. Re-check the vendor pages when an app updates; settings
locations move.

## Decisions

* **Subscription first, no API keys.** Every app below signs in with the user's account (Claude,
  ChatGPT, Google, Grok, Copilot) except the plain OpenAI API backend, which stays as a last resort
  and is labeled as billed per use.
* **One server, stdio, launched by `uv`.** Every app gets the same entry:
  `<full path to uv> run --quiet --directory <repo>/mcp wow-forever-guide-mcp`. The full path matters:
  desktop apps (macOS especially) don't get the shell's PATH. `--http PORT` exists for apps that
  only take a URL, bound to 127.0.0.1.
* **We only edit our own entry.** Keep everything else, back up to a time-stamped `.bak-<time>` (newest 5 kept), write a temp file and swap it in, refuse to write a
  file we can't parse, write nothing unless the player runs `--connect` or says yes in the
  installer. Claude Code is changed through its own CLI (`claude mcp add --scope user`).
* **Tool annotations** on every tool (`readOnlyHint`, `openWorldHint` for the web lookups, and
  non-destructive idempotent writes for `set_plan` / `set_bars` / `set_focus`) so apps that ask
  before writes can tell them apart.
* **The server explains itself.** `INSTRUCTIONS` has a "how the pieces fit" section and
  `system_info` reports the OS, WoW folder, our addons and which AI apps are installed/connected,
  so any connected AI can diagnose setup.
* **ChatGPT on the web is not supported:** its developer mode only takes remote (internet) MCP
  servers, which would mean exposing the player's PC. The ChatGPT desktop app shares Codex's
  settings, so it is covered by the `codex` entry.

## The apps

| id | App | Sign-in | Settings file (Windows / macOS / Linux) | Format |
|---|---|---|---|---|
| claude-desktop | Claude Desktop | Claude account | `%APPDATA%\Claude\claude_desktop_config.json` / `~/Library/Application Support/Claude/claude_desktop_config.json` / `~/.config/Claude/claude_desktop_config.json` | JSON `mcpServers` |
| claude-code | Claude Code (CLI, VS Code, JetBrains) | Claude Pro/Max/Team | `~/.claude.json` via `claude mcp add --scope user` | CLI |
| codex | ChatGPT desktop app, Codex CLI, Codex IDE extension | Sign in with ChatGPT | `$CODEX_HOME/config.toml` (default `~/.codex/config.toml`) on all three | TOML `[mcp_servers.<name>]` |
| gemini | Gemini CLI | Sign in with Google | `~/.gemini/settings.json` | JSON `mcpServers` (+ `trust`) |
| grok | Grok Build (terminal) | Grok subscription | `~/.grok/config.toml` | TOML `[mcp_servers.<name>]` |
| cursor | Cursor / Grok Build agents window | Cursor or Grok plan | `~/.cursor/mcp.json` | JSON `mcpServers`, `"type": "stdio"` |
| copilot | GitHub Copilot CLI | Copilot plan | `$COPILOT_HOME/mcp-config.json` (default `~/.copilot/`) | JSON `mcpServers`, `type`, `tools: ["*"]` |
| lmstudio | LM Studio | none (local models) | `%USERPROFILE%\.lmstudio\mcp.json` / `~/.lmstudio/mcp.json` | JSON `mcpServers` (UNCONFIRMED: one report of `~/.cache/lm-studio/mcp.json`) |

Notes per vendor:

* **Anthropic.** Claude Desktop runs on all three systems per modelcontextprotocol.io (the MCPB
  bundle docs list only darwin/win32). Logs: `~/Library/Logs/Claude`, `%APPDATA%\Claude\logs`,
  `~/.config/Claude/logs`. Desktop Extensions (`.mcpb`, `manifest_version` 0.4 for `server.type:
  "uv"`) are a possible one-click install later; not built yet.
* **OpenAI.** One `config.toml` serves the ChatGPT desktop app, Codex CLI and the IDE extension.
  Credentials from "Sign in with ChatGPT" live in `~/.codex/auth.json` or the OS keyring. Known
  bug openai/codex#38162: the ChatGPT desktop app lists local MCP tools but doesn't expose them in
  Chat (Windows and macOS, Aug to Sep 2026); Codex sessions work. `codex exec` is the headless mode
  (read-only sandbox by default, prompt from stdin with `-`, `-o FILE` for the last message).
* **Google.** `gemini mcp add -s user ...` writes the same entry. Workspace accounts need a Cloud
  project; free personal accounts and Google AI Pro/Ultra work directly. Headless `-p` reuses the
  cached sign-in; `--allowed-mcp-server-names` limits it to our server. `trust: true` skips the
  per-call confirmation for our server only, which a background run needs.
* **xAI.** Grok Build reads `~/.grok/config.toml`, project `.grok/config.toml`, and also
  `~/.claude.json`, `.cursor/mcp.json` and `.mcp.json` (its own config wins). `grok mcp doctor`
  checks the setup. Headless: `grok -p`. Its permissions page didn't load during research, so how
  a headless run approves MCP calls is UNCONFIRMED.
* **GitHub.** `~/.copilot/mcp-config.json` is the Copilot CLI's file. Copilot Chat in VS Code keeps its
  own `mcp.json` (user profile, or `.vscode/mcp.json` per workspace) with a top-level `servers` key, so
  `--connect copilot` doesn't reach it; SETUP.md shows the entry to add by hand. (Corrected 2026-12-12
  after review: the earlier note said VS Code read the CLI's file. Exact VS Code file location and
  menu names UNCONFIRMED.)
* **Local models.** LM Studio as an MCP host (above). Ollama and llama.cpp have no MCP host of
  their own; the companion talks to them directly (`local_ai.py`) and feeds them our tools.

## Companion backends (background planning)

Auto-pick order: `claude` > `codex` > `gemini` > `grok` (each only if installed, and for the last
three only if our server is connected) > a running local server > `OPENAI_API_KEY`.

| backend | Command | Status |
|---|---|---|
| claude | `claude -p ... --mcp-config <temp> --strict-mcp-config --allowedTools <our tools> --permission-mode dontAsk` | tested |
| codex | `codex exec --skip-git-repo-check --sandbox read-only -o <file> -` (prompt on stdin) | UNCONFIRMED |
| gemini | `gemini --allowed-mcp-server-names wow-forever-guide --output-format text -p ...` | UNCONFIRMED |
| grok | `grok -p ...` | UNCONFIRMED |
| ollama / llamacpp / local | OpenAI-style chat API on localhost | tested |
| openai | Responses API with `OPENAI_API_KEY` (billed per use) | tested |

## Sources (vendor docs read in December 2026)

* Model Context Protocol, "connect to local MCP servers" (Claude Desktop paths and logs): https://modelcontextprotocol.io
* MCP Bundles (`.mcpb`) manifest spec: github.com/modelcontextprotocol/mcpb
* Claude Code docs, MCP page (`claude mcp add`, scopes, `~/.claude.json`, `.mcp.json`)
* OpenAI Codex docs: MCP, configuration reference, non-interactive mode (`codex exec`), authentication
* OpenAI ChatGPT developer mode docs (remote MCP servers only)
* openai/codex issue #38162: https://github.com/openai/codex/issues/38162
* Gemini CLI docs: MCP servers, authentication, headless mode (github.com/google-gemini/gemini-cli)
* Grok Build docs, MCP servers: https://docs.grok.com/build/features/mcp-servers (Cursor's old MCP doc now redirects here)
* GitHub Copilot docs: MCP servers for Copilot (VS Code and CLI)
* LM Studio docs: MCP (`mcp.json`)

Exact deep links change often; search the vendor's docs for "MCP" if one moves.
