#!/usr/bin/env bash
# Back up the database and uploaded books from the running backend container.
# Safe while the app is running (SQLite online backup). Keeps the newest KEEP_DAYS days.
#
#   scripts/backup-db.sh [backup-root]      # default ~/backups
#   APP_DIR=<repo> overrides the repo folder (default: the folder this script lives in, up one).
set -euo pipefail

cd "${APP_DIR:-$(dirname "$0")/..}"
ROOT="${1:-$HOME/backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
DEST="$ROOT/$(date +%F_%H%M)"
TMP=/app/data/.backup-tmp.db

mkdir -p "$DEST"
docker compose exec -T backend python -c "
import sqlite3
src = sqlite3.connect('data/adaptive_trainer.db')
dst = sqlite3.connect('$TMP')
src.backup(dst)
dst.close()
ok = sqlite3.connect('$TMP').execute('PRAGMA integrity_check').fetchone()[0]
assert ok == 'ok', ok
" < /dev/null
CID="$(docker compose ps -q backend)"
docker cp "$CID:$TMP" "$DEST/adaptive_trainer.db"
docker compose exec -T backend rm -f "$TMP" < /dev/null
docker cp "$CID:/app/data/books" "$DEST/books"

find "$ROOT" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAYS" -exec rm -rf {} +
echo "backup written to $DEST"
