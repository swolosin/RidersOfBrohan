#!/bin/bash
# Riders of Brohan - install / update the addons into WoW Forever (macOS). Close the game first.
# First time: right-click this file > Open (macOS blocks downloaded scripts on double-click).
DIR="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v uv >/dev/null 2>&1; then
  uv run --quiet --directory "$DIR/mcp" python "$DIR/tools/install.py" "$@"
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  python3 "$DIR/tools/install.py" "$@"
else
  echo "Needs uv (one-time install). Paste this into Terminal, then run Install again:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
fi
read -r -p "Press Enter to close."
