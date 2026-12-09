#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

os_name="$(uname -s | tr '[:upper:]' '[:lower:]')"
case "$os_name" in
  linux*)  app_name="viewer-linux" ;;
  darwin*) app_name="viewer-macos" ;;
  *)       app_name="viewer-$os_name" ;;
esac

pyinstaller --onefile --windowed --clean --noconfirm \
  --name "$app_name" --collect-all fitz viewer.py

echo "Готово: dist/$app_name"
