#!/bin/bash
# Riders of Brohan - install / update the addons into WoW Forever (macOS). Close the game first.
# First time: right-click this file > Open (macOS blocks downloaded scripts on double-click).
# macOS Sequoia (15) and later: double-click once, then System Settings > Privacy & Security > Open Anyway,
# or run `bash Install.command` in Terminal from this folder.
DIR="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
rc=1
if [ ! -f "$DIR/tools/install.py" ]; then
  echo "Unzip the whole folder first, then run this from the extracted folder (tools/install.py is missing)."
  [ -t 0 ] && read -r -p "Press Enter to close."
  exit 1
fi
if command -v uv >/dev/null 2>&1; then
  uv run --quiet --directory "$DIR/mcp" python "$DIR/tools/install.py" "$@"; rc=$?
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  python3 "$DIR/tools/install.py" "$@"; rc=$?   # the installer itself needs only the standard library
else
  command -v python3 >/dev/null 2>&1 && echo "Found $(python3 --version 2>&1), but this needs Python 3.11 or newer (or uv)."
  echo "Needs uv (one-time install). Paste this into Terminal, then run Install again:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
fi
# keep the window open when double-clicked; don't wait when run from a script
[ -t 0 ] && read -r -p "Press Enter to close."
exit "$rc"
