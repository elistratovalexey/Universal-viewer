#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:-}"
if [[ -z "$VERSION" ]]; then
  echo "Использование: ./scripts/release.sh 1.0.0"
  exit 1
fi
[[ "$VERSION" =~ ^v ]] || VERSION="v$VERSION"

if [[ -n "$(git status --porcelain)" ]]; then
  echo "Ошибка: есть незакоммиченные изменения."
  exit 1
fi
if git rev-parse "$VERSION" >/dev/null 2>&1; then
  echo "Ошибка: тег $VERSION уже существует."
  exit 1
fi

git tag -a "$VERSION" -m "Release $VERSION"
git push origin "$VERSION"
echo "Тег $VERSION отправлен. Сборка: вкладка Actions на GitHub."
