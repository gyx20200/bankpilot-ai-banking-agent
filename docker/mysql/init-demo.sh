#!/bin/sh
# BankPilot 演示库初始化（仅容器首次启动、数据卷为空时由 mysql 官方 entrypoint 调用）。
#
# 为什么需要这个脚本而不是直接把 database/*.sql 挂到 initdb.d：
#   1. 01~07 建的是 bankpilot 库，08~19 是按 bankpilot_day7_test 写的增量迁移；
#   2. 01 里的应用账号密码是占位符 REPLACE_WITH_YOUR_LOCAL_PASSWORD，容器里必须换成真实值；
#   3. 必须按文件名顺序串行执行，且全部在同一个库里完成（演示环境不复制库）。
set -eu

DB="bankpilot"
APP_PWD="${MYSQL_PASSWORD:-bankpilot_app}"
ROOT_PWD="${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD 必须设置}"
SQL_DIR="/sql"

log() { echo "[bankpilot-init] $*"; }

run_sql() {
    log "import $(basename "$1")"
    sed -e "s|REPLACE_WITH_YOUR_LOCAL_PASSWORD|${APP_PWD}|g" \
        -e "s|bankpilot_day7_test|${DB}|g" "$1" \
        | mysql --default-character-set=utf8mb4 -uroot -p"${ROOT_PWD}" "${DB}"
}

# 基础库：建库 + Day1~Day6 表结构与演示数据
for f in "${SQL_DIR}"/01_*.sql "${SQL_DIR}"/02_*.sql "${SQL_DIR}"/03_*.sql \
         "${SQL_DIR}"/04_*.sql "${SQL_DIR}"/05_*.sql "${SQL_DIR}"/06_*.sql \
         "${SQL_DIR}"/07_*.sql; do
    [ -f "$f" ] && run_sql "$f"
done

# Day7+ 增量：多用户认证、AA、定时转账、审计、会话、恢复 Claim、投资/卡/生活/生日演示数据
for f in "${SQL_DIR}"/08_*.sql "${SQL_DIR}"/09_*.sql "${SQL_DIR}"/1[0-9]_*.sql; do
    [ -f "$f" ] && run_sql "$f"
done

log "schema ready: $(mysql --default-character-set=utf8mb4 -uroot -p"${ROOT_PWD}" -N -e \
    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='${DB}'") tables in ${DB}"
