#!/usr/bin/env sh
# Откат на предыдущую выложенную версию: образы уже есть на сервере, пересборки нет.
# ./infra/rollback.sh            — на версию перед текущей
# ./infra/rollback.sh <версия>   — на конкретную версию из infra/releases.log
#
# Миграции базы назад не откатываются: каждая миграция должна быть совместима с предыдущей
# версией кода (сначала добавляем поле, удаляем — в следующем выпуске). См. docs/RUNBOOK.md.
set -eu
cd "$(dirname "$0")"

if [ "${1:-}" ]; then
  TARGET="$1"
else
  TARGET="$(tail -n 2 releases.log | head -n 1)"
fi
CURRENT="$(tail -n 1 releases.log)"
if [ -z "$TARGET" ] || [ "$TARGET" = "$CURRENT" ]; then
  echo "Нет предыдущей версии для отката (releases.log: $(tr '\n' ' ' < releases.log))" >&2
  exit 1
fi
for repo in rise-backend rise-web; do
  docker image inspect "$repo:$TARGET" >/dev/null 2>&1 || { echo "Нет образа $repo:$TARGET на сервере" >&2; exit 1; }
done

START=$(date +%s)
RELEASE="$TARGET" docker compose -f compose.prod.yaml --env-file .env up -d --no-build backend worker beat web
RELEASE="$TARGET" docker compose -f compose.prod.yaml --env-file .env exec -T backend \
  python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=10)"
echo "$TARGET" >> releases.log
echo "Откат с $CURRENT на $TARGET за $(( $(date +%s) - START )) с"
