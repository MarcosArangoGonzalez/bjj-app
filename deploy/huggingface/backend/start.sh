#!/usr/bin/env bash
set -euo pipefail

cleanup() {
  if [[ -n "${PG_PID:-}" ]] && kill -0 "$PG_PID" 2>/dev/null; then
    pg_ctl -D "$PGDATA" -m fast -w stop || true
  fi
}
trap cleanup EXIT TERM INT

docker-entrypoint.sh postgres &
PG_PID=$!

until pg_isready -h 127.0.0.1 -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
  sleep 1
done

exec java -jar /app/app.jar
