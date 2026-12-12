# Distribution and "bring your own AI" plan (researched 2026-12-11)

## Where it lives
- **GitHub (public, GPL-3.0)** is the home: addons, companion, MCP server, playbooks, AGENTS.md.
- **BigWigs packager** GitHub Action builds one zip per version tag and uploads it to GitHub Releases,
  CurseForge, Wago and WoWInterface. Project IDs go in the TOC (`X-Curse-Project-ID`, `X-Wago-ID`,
  `X-WoWI-ID`); API tokens are repo secrets. Don't push workflow edits after tagging (re-uploads the tag).
- Addon stores list only the addons; the listing links to GitHub for the AI part.
- Blizzard UI policy: free, no ads, no donation asks in game, code fully visible (no obfuscation). We comply.
- Before going public: confirm EverlookDB is OK with its data shipped in a public addon (no published terms found).

## The brain (companion)
- One provider layer, two code paths:
  1. **OpenAI-compatible chat + tools**: OpenAI, OpenRouter (any model, one key), Gemini (OpenAI endpoint),
     Groq, local Ollama / LM Studio. Same request format, different base URL.
  2. **Anthropic API** (native SDK).
  3. Subscription CLIs: `claude -p`, `codex exec`, `gemini -p`, `grok -p` (all wired up; the last three UNCONFIRMED).
- Write our own small tool loop over the MCP tools (we already own both ends). **No LiteLLM**: its PyPI
  package was compromised twice in 2026 (March 1.82.7/1.82.8, October 1.107.0) with credential stealers,
  and this app holds users' API keys. Pin and hash every dependency.
- Keys in Windows Credential Manager (`keyring`), never in files.
- Local models: done (`local_ai.py`). Ollama's own `/api/chat` is used because its OpenAI-style endpoint can't set
  the context size. Small models are weak at multi-step planning, so they only pick and order quests.

## Plugging into AI apps the user already has
Done (2026-12-12): `tools/install.py --connect` writes our entry into each app's own settings, signed in
with the user's subscription. Table, sources and decisions: `docs/research/2026-12-12_ai_connections.md`.
- **Claude Desktop, ChatGPT desktop / Codex, Gemini CLI, Grok Build, Cursor, Copilot, LM Studio**: local
  stdio MCP via `clients.py`; **Claude Code** via `claude mcp add --scope user`.
- **Claude Desktop** could also get a `.mcpb` bundle (double-click install, `manifest_version` 0.4 for a
  `uv` server). Not built yet; the directory no longer takes MCPB, so it would ship from GitHub Releases.
- **ChatGPT web**: developer-mode connectors are remote (HTTPS) only and plan-gated; local servers don't
  load. Not worth a tunnel. Point ChatGPT users at the ChatGPT desktop app / Codex, which share one config.
- **AGENTS.md** at repo root (Codex, Cursor, Copilot, Jules, Aider, Windsurf, Zed read it; Claude Code
  behind a flag, so keep CLAUDE.md pointing at it; GEMINI.md does the same for Gemini CLI). Tells any coding agent how to install, connect and
  run the /rob sync loop.

## Platforms
- WoW Forever ships for **Windows and macOS** (Apple Silicon + Intel); Linux runs it through Wine/Proton.
- `mcp/wowguide_mcp/wowpaths.py` detects the OS and the game: Windows registry (both views) + common folders on
  every drive; macOS /Applications and ~/Applications; Linux Wine prefixes (Lutris, Proton, Bottles, ~/.wine).
- `tools/install.py` (stdlib only) + launchers per OS; secrets in Credential Manager / Keychain / Secret Service;
  notifications via PowerShell / osascript / notify-send; screenshots via window capture (Windows) or the game's
  own Screenshots folder (others).

## Packaging the companion
- Windows exe via **Nuitka standalone (folder, not onefile)**, zipped in the GitHub release; fewer AV false
  positives than PyInstaller onefile. Unsigned means a SmartScreen "More info > Run anyway" the first time;
  signing costs ~$300+/yr, skip for now. Also keep `uv run` for people with Python.
- Build per OS on GitHub Actions runners (windows-latest, macos-14 for Apple Silicon, macos-13 for Intel,
  ubuntu-latest); Nuitka can't cross-compile. macOS without a $99/yr Apple Developer ID (notarization)
  means right-click > Open the first time, same as the .command launchers today.
