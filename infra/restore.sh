#!/usr/bin/env sh
# Восстановление из резервной копии: ./infra/restore.sh infra/backups/<время>
# На чистом сервере: поднять стек (deploy.sh), скачать копию из хранилища в infra/backups, запустить этот скрипт.
# База заменяется целиком, файлы — поверх. Перед этим сайт лучше остановить: docker compose ... stop web backend worker beat
set -eu
DIR="$(cd "$1" && pwd)"
cd "$(dirname "$0")"
COMPOSE_FILE="${COMPOSE_FILE:-compose.prod.yaml}"
ENV_FILE="${ENV_FILE:-.env}"
compose() { docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "$@"; }

( cd "$DIR" && sha256sum -c SHA256SUMS )
START=$(date +%s)
compose up -d db
compose exec -T db sh -c 'until pg_isready -U rise -d rise >/dev/null; do sleep 1; done'
compose exec -T db pg_restore -U rise -d rise --clean --if-exists --no-owner --single-transaction < "$DIR/db.dump"
compose up -d backend
compose exec -T backend tar -C /app/backend -xzf - < "$DIR/files.tar.gz"
compose exec -T backend python manage.py migrate --noinput
echo "Восстановлено из $DIR за $(( $(date +%s) - START )) с"
