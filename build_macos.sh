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

echo "Installing dependencies and PyInstaller..."
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

echo "Building LightFlow for macOS (Apple Silicon arm64)..."
python package_macos.py --arch arm64 "$@"
