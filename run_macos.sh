#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 not found. Please install Python 3.10+ first." >&2
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment (.venv)..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if ! python -c "import PySide6" >/dev/null 2>&1; then
  echo "Installing dependencies from requirements.txt..."
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
fi

echo "Starting LightFlow..."
exec python main.py "$@"
