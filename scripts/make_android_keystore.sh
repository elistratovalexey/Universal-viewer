#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f universal-viewer.keystore ]; then
  echo "universal-viewer.keystore уже существует — НЕ перезаписываю (ключ должен быть вечным)!"
  exit 1
fi
keytool -genkeypair -v -keystore universal-viewer.keystore \
  -alias universal-viewer -keyalg RSA -keysize 2048 -validity 10000
echo ""
echo "=== Скопируйте эту строку в секрет ANDROID_KEYSTORE_BASE64 ==="
base64 -w0 universal-viewer.keystore
echo ""
