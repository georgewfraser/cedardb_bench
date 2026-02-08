#!/usr/bin/env bash
set -euo pipefail

duck_output="$(duckdb -batch -noheader -init /dev/null -list -c "select 'hello, world!';")"
if [ "${duck_output}" != "hello, world!" ]; then
  echo "DuckDB check failed. Expected 'hello, world!', got '${duck_output}'." >&2
  exit 1
fi
echo "DuckDB: ${duck_output}"

mkdir -p /tmp/cedardb-check
cedardb -createdb -address="" -pgSocketDir=/tmp -port=5432 /tmp/cedardb-check/database >/tmp/cedardb-check.log 2>&1 &
cedardb_pid="$!"

cleanup() {
  kill -INT "${cedardb_pid}" >/dev/null 2>&1 || true
  wait "${cedardb_pid}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

for _ in $(seq 1 30); do
  if pg_isready -h /tmp -p 5432 -U postgres >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! pg_isready -h /tmp -p 5432 -U postgres >/dev/null 2>&1; then
  echo "CedarDB failed to become ready. Log output:" >&2
  cat /tmp/cedardb-check.log >&2
  exit 1
fi

cedar_output="$(PGHOST=/tmp PGHOSTADDR= psql -p 5432 -U postgres -d postgres -tA -c "select 'hello, world!';")"
if [ "${cedar_output}" != "hello, world!" ]; then
  echo "CedarDB check failed. Expected 'hello, world!', got '${cedar_output}'." >&2
  exit 1
fi
echo "CedarDB: ${cedar_output}"
