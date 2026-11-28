#!/usr/bin/env sh
# Выкладка на сервере: собрать образы с тегом версии, применить миграции, перезапустить сервисы.
# Запуск из корня репозитория на сервере: ./infra/deploy.sh
# Откат на предыдущую версию — ./infra/rollback.sh (без пересборки, около минуты).
set -eu
cd "$(dirname "$0")"

RELEASE="$(git rev-parse --short HEAD)"
export RELEASE

compose() {
  docker compose -f compose.prod.yaml --env-file .env "$@"
}

compose build
compose up -d db redis
compose run --rm backend python manage.py migrate --noinput
compose up -d --remove-orphans
compose exec -T backend python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=10)"

# История выкладок: последняя строка — текущая версия, предпоследняя — куда откатываться.
if [ "$(tail -n 1 releases.log 2>/dev/null || true)" != "$RELEASE" ]; then
  echo "$RELEASE" >> releases.log
fi
# Храним образы трёх последних версий, остальные удаляем.
KEEP="$(tail -n 3 releases.log | tr '\n' '|' | sed 's/|$//')"
for repo in rise-backend rise-web; do
  docker images "$repo" --format '{{.Tag}}' | grep -vE "^(latest|$KEEP)$" | while read -r tag; do
    docker rmi "$repo:$tag" >/dev/null 2>&1 || true
  done
done

compose ps
echo "Версия $RELEASE выложена: https://$(grep '^SITE_DOMAIN=' .env | cut -d= -f2)/ru/status"
