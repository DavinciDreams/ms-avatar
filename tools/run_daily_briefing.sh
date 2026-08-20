#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
CONFIG_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/daily-briefing.env"

cd "$REPO_ROOT"

if [[ -f "$CONFIG_FILE" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$CONFIG_FILE"
  set +a
fi

/usr/bin/python3 "$SCRIPT_DIR/daily_briefing.py"
