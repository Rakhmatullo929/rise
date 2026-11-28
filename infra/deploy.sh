#!/usr/bin/env sh
# Выкладка на сервере: собрать образы, применить миграции, перезапустить сервисы.
# Запуск из корня репозитория на сервере: ./infra/deploy.sh
set -eu
cd "$(dirname "$0")"

compose() {
  docker compose -f compose.prod.yaml --env-file .env "$@"
}

compose build
compose up -d db redis
compose run --rm backend python manage.py migrate --noinput
compose up -d --remove-orphans
compose exec -T backend python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health', timeout=10)"
compose ps
docker image prune -f >/dev/null
echo "Готово: https://$(grep '^SITE_DOMAIN=' .env | cut -d= -f2)/ru/status"
