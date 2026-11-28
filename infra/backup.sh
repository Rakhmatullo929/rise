#!/usr/bin/env sh
# Ежедневная резервная копия: база (pg_dump) и файлы (фото товаров и примерочной) — в другое хранилище.
# Cron на сервере:  15 3 * * *  cd /srv/rise && ./infra/backup.sh >> /var/log/rise-backup.log 2>&1
#
# Куда: S3-совместимое хранилище (Backblaze B2, Cloudflare R2, хранилище Contabo) через rclone.
# Переменные в infra/.env: BACKUP_S3_ENDPOINT, BACKUP_S3_BUCKET, BACKUP_S3_ACCESS_KEY, BACKUP_S3_SECRET_KEY,
# BACKUP_KEEP_DAYS (по умолчанию 30). Без них копия остаётся только локально в infra/backups.
set -eu
cd "$(dirname "$0")"
COMPOSE_FILE="${COMPOSE_FILE:-compose.prod.yaml}"
ENV_FILE="${ENV_FILE:-.env}"
compose() { docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "$@"; }
env_value() { grep "^$1=" "$ENV_FILE" 2>/dev/null | cut -d= -f2- || true; }

STAMP="$(date -u +%Y-%m-%dT%H%MZ)"
DIR="backups/$STAMP"
mkdir -p "$DIR"

compose exec -T db pg_dump -U rise -d rise --format=custom --no-owner > "$DIR/db.dump"
compose exec -T backend tar -C /app/backend -czf - media private > "$DIR/files.tar.gz"
( cd "$DIR" && sha256sum db.dump files.tar.gz > SHA256SUMS )
echo "Локальная копия: $DIR ($(du -sh "$DIR" | cut -f1))"

BUCKET="$(env_value BACKUP_S3_BUCKET)"
if [ -n "$BUCKET" ]; then
  docker run --rm -v "$PWD/backups:/backups:ro" \
    -e RCLONE_CONFIG_DEST_TYPE=s3 -e RCLONE_CONFIG_DEST_PROVIDER=Other \
    -e RCLONE_CONFIG_DEST_ENDPOINT="$(env_value BACKUP_S3_ENDPOINT)" \
    -e RCLONE_CONFIG_DEST_ACCESS_KEY_ID="$(env_value BACKUP_S3_ACCESS_KEY)" \
    -e RCLONE_CONFIG_DEST_SECRET_ACCESS_KEY="$(env_value BACKUP_S3_SECRET_KEY)" \
    rclone/rclone:1.69 copy "/backups/$STAMP" "dest:$BUCKET/$STAMP"
  KEEP="$(env_value BACKUP_KEEP_DAYS)"
  docker run --rm \
    -e RCLONE_CONFIG_DEST_TYPE=s3 -e RCLONE_CONFIG_DEST_PROVIDER=Other \
    -e RCLONE_CONFIG_DEST_ENDPOINT="$(env_value BACKUP_S3_ENDPOINT)" \
    -e RCLONE_CONFIG_DEST_ACCESS_KEY_ID="$(env_value BACKUP_S3_ACCESS_KEY)" \
    -e RCLONE_CONFIG_DEST_SECRET_ACCESS_KEY="$(env_value BACKUP_S3_SECRET_KEY)" \
    rclone/rclone:1.69 delete "dest:$BUCKET" --min-age "${KEEP:-30}d"
  echo "Отправлено в $BUCKET/$STAMP"
fi

# Локально держим три последние копии.
ls -1d backups/*/ | sort -r | tail -n +4 | xargs rm -rf
# Отметка для оповещений: сервер проверяет, что копия была за последние сутки.
compose exec -T backend sh -c 'date -u > /app/backend/media/.backup-ok'
