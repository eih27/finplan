#!/bin/bash
# Project-only MySQL server: own data folder (.mysql/) and own port (3307).
# It never touches a MySQL you already run on 3306.
#   database/local_mysql.sh start | stop | status
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${MYSQL_BIN:-/usr/local/mysql/bin}"
DIR="$ROOT/.mysql"
# Unix socket paths are limited to ~100 characters, so keep it in a short folder.
SOCK="/tmp/finplan_mysql_$(id -u).sock"

if [ ! -f "$ROOT/.env" ]; then
  PW="$(openssl rand -hex 16)"
  (umask 077; sed "s/choose-a-local-password/$PW/" "$ROOT/.env.example" > "$ROOT/.env")
fi
set -a; source "$ROOT/.env"; set +a

running() { [ -f "$DIR/mysqld.pid" ] && kill -0 "$(cat "$DIR/mysqld.pid")" 2>/dev/null; }

case "${1:-}" in
  start)
    if running; then echo "already running on port $FINPLAN_DB_PORT"; exit 0; fi
    mkdir -p "$DIR"; chmod 700 "$DIR"
    NEW=0
    if [ ! -d "$DIR/data" ]; then
      "$BIN/mysqld" --no-defaults --initialize-insecure --datadir="$DIR/data" --log-error="$DIR/init.log"
      NEW=1
    fi
    nohup "$BIN/mysqld" --no-defaults --datadir="$DIR/data" --port="$FINPLAN_DB_PORT" \
      --bind-address=127.0.0.1 --local-infile=ON --innodb-buffer-pool-size=1G --socket="$SOCK" --mysqlx=OFF \
      --pid-file="$DIR/mysqld.pid" --log-error="$DIR/mysqld.log" >/dev/null 2>&1 &
    for _ in $(seq 1 60); do
      "$BIN/mysqladmin" --no-defaults --socket="$SOCK" -u root ping >/dev/null 2>&1 && break
      sleep 0.5
    done
    if [ "$NEW" = 1 ]; then
      "$BIN/mysql" --no-defaults --socket="$SOCK" -u root <<SQL
CREATE DATABASE IF NOT EXISTS $FINPLAN_DB_NAME CHARACTER SET utf8mb4;
CREATE USER IF NOT EXISTS '$FINPLAN_DB_USER'@'127.0.0.1' IDENTIFIED BY '$FINPLAN_DB_PASSWORD';
CREATE USER IF NOT EXISTS '$FINPLAN_DB_USER'@'localhost' IDENTIFIED BY '$FINPLAN_DB_PASSWORD';
GRANT ALL ON $FINPLAN_DB_NAME.* TO '$FINPLAN_DB_USER'@'127.0.0.1';
GRANT ALL ON $FINPLAN_DB_NAME.* TO '$FINPLAN_DB_USER'@'localhost';
SQL
    fi
    running && echo "started on 127.0.0.1:$FINPLAN_DB_PORT" || { tail -20 "$DIR/mysqld.log"; exit 1; } ;;
  stop)
    running && kill "$(cat "$DIR/mysqld.pid")" && echo stopped || echo "not running" ;;
  status) running && echo "running on port $FINPLAN_DB_PORT" || echo "not running" ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
