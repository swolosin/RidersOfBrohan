#!/bin/bash
# Riders of Brohan - AI companion (macOS). Leave this window open while you play.
# First time: right-click > Open; on macOS Sequoia (15) and later System Settings > Privacy & Security >
# Open Anyway, or run `bash "Start Companion.command"` in Terminal from this folder.
# It uses the AI app you're already signed in to, with your normal subscription (no API key):
#   Claude Code, Codex (ChatGPT plan), Gemini CLI or Grok Build. Connect them once with
#   ./Install.command --connect all
# To pick one:  ./'Start Companion.command' --backend codex --save     (claude | codex | gemini | grok | ollama | llamacpp | local)
# A model on your own computer (Ollama, llama.cpp, LM Studio): see section 3 of SETUP.md.
DIR="$(cd "$(dirname "$0")" && pwd)"
# Where uv and the AI apps' installers usually put their programs, in case this window didn't get them.
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$HOME/.npm-global/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo "Needs uv (one-time install). Paste this into Terminal, then run this again:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  [ -t 0 ] && read -r -p "Press Enter to close."
  exit 1
fi
uv run --quiet --directory "$DIR/mcp" wow-forever-guide-companion "$@"
rc=$?
[ -t 0 ] && read -r -p "Press Enter to close."
exit "$rc"
