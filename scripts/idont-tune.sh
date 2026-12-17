#!/usr/bin/env bash
# IDONT PANEL: best-effort database tuning for large user counts (15-20k+). Safe to re-run.
# Usage: idont-tune.sh <APP_DIR> [APP_NAME]   Never fails the caller.
APP_DIR="${1:-/opt/idontpanel}"; APP_NAME="${2:-}"
ENV_FILE="$APP_DIR/.env"
[[ -s "$ENV_FILE" ]] || exit 0
getenv() { sed -nE "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*\"?([^\"]*)\"?.*$/\1/p" "$ENV_FILE" | tail -n1; }
URL="$(getenv SQLALCHEMY_DATABASE_URL)"
RAM_MB="$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 4096)"
find_db() { docker ps ${APP_NAME:+--filter "label=com.docker.compose.project=$APP_NAME"} --format '{{.ID}} {{.Image}}' 2>/dev/null | grep -i -E "$1" | head -n1 | cut -d' ' -f1; }
case "$URL" in
  postgresql*)
    CID="$(find_db 'postgres|timescale')"; [[ -n "$CID" ]] || exit 0
    DBU="$(getenv DB_USER)"; DBU="${DBU:-postgres}"
    SB=$(( RAM_MB / 8 )); (( SB > 2048 )) && SB=2048; (( SB < 128 )) && SB=128
    EC=$(( RAM_MB / 3 ))
    for kv in "shared_buffers=${SB}MB" "effective_cache_size=${EC}MB" "work_mem=8MB" "maintenance_work_mem=128MB" \
      "wal_compression=on" "checkpoint_timeout=15min" "max_wal_size=2GB" "checkpoint_completion_target=0.9" \
      "random_page_cost=1.1" "autovacuum_vacuum_scale_factor=0.05" \
      "autovacuum_analyze_scale_factor=0.05"; do
      docker exec "$CID" psql -U "$DBU" -qc "ALTER SYSTEM SET ${kv%%=*} = '${kv#*=}'" >/dev/null 2>&1
    done
    [[ "${IDONT_TUNE_FAST_COMMIT:-0}" != 1 ]] || docker exec "$CID" psql -U "$DBU" -qc "ALTER SYSTEM SET synchronous_commit = 'off'" >/dev/null 2>&1
    docker exec "$CID" psql -U "$DBU" -qc "SELECT pg_reload_conf()" >/dev/null 2>&1
    echo "[tune] PostgreSQL tuned (shared_buffers needs a DB restart to apply)." ;;
  mysql*|mariadb*)
    CID="$(find_db 'mysql|mariadb')"; [[ -n "$CID" ]] || exit 0
    PW="$(getenv DB_PASSWORD)"; [[ -n "$PW" ]] || PW="$(getenv MYSQL_ROOT_PASSWORD)"
    BP=$(( RAM_MB / 4 )); (( BP > 3072 )) && BP=3072; (( BP < 128 )) && BP=128
    docker exec -e MYSQL_PWD="$PW" "$CID" sh -c "mysql -uroot -e \"SET GLOBAL innodb_flush_log_at_trx_commit=2; SET GLOBAL innodb_buffer_pool_size=$((BP*1024*1024));\"" >/dev/null 2>&1 \
      && echo "[tune] MySQL/MariaDB tuned (runtime values; re-applied on every update)." ;;
  sqlite*) echo "[tune] SQLite detected: for 15k+ users migrate to PostgreSQL (install with --database postgresql)." ;;
esac
exit 0
