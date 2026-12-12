#!/bin/bash
# Riders of Brohan - AI companion (Linux). Leave this window open while you play.
# Using OpenAI instead of Claude Code: add  export OPENAI_API_KEY=sk-...  to ~/.bashrc, then reopen.
# Using a model on your own PC (Ollama, llama.cpp, LM Studio): see section 2 of SETUP.md.
DIR="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
[ -f "$HOME/.bashrc" ] && source "$HOME/.bashrc" >/dev/null 2>&1
if ! command -v uv >/dev/null 2>&1; then
  echo "Needs uv (one-time install). Paste this into Terminal, then run this again:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  read -r -p "Press Enter to close."; exit 1
fi
uv run --quiet --directory "$DIR/mcp" wow-forever-guide-companion "$@"
read -r -p "Press Enter to close."
