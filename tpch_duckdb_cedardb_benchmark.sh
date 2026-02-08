#!/usr/bin/env bash
set -euo pipefail

# End-to-end benchmark:
# 1) Generate TPCH data with DuckDB tpch extension at scale factor SF.
# 2) Export Parquet once.
# 3) Load the same Parquet files into DuckDB and CedarDB.
# 4) Run TPCH queries Q1..Q22 on both.
# 5) Print per-query runtime table and geomean.

cpu_count() {
  getconf _NPROCESSORS_ONLN 2>/dev/null || nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 1
}

SCALE_FACTOR="${SCALE_FACTOR:-0.1}"
WORK_ROOT="${WORK_ROOT:-$PWD/tpch_sf${SCALE_FACTOR}}"
THREADS="${THREADS:-$(cpu_count)}"

TABLES=(region nation part supplier partsupp customer orders lineitem)
QUERY_START=1
QUERY_END=22

GEN_DB="${WORK_ROOT}/tpch_generate.duckdb"
DUCK_DB="${WORK_ROOT}/duckdb_tpch_sf${SCALE_FACTOR}.duckdb"
DATA_DIR="${WORK_ROOT}/data_parquet"
QUERY_DIR="${WORK_ROOT}/queries"
RESULT_DIR="${WORK_ROOT}/results"
CEDAR_DIR="${WORK_ROOT}/cedardb_data"
CEDAR_SOCKET_DIR="${CEDAR_SOCKET_DIR:-/tmp/cedardb_tpch_socket_${USER:-user}_$$}"
CEDAR_LOG="${WORK_ROOT}/cedardb.log"
SCHEMA_SQL="${WORK_ROOT}/schema.sql"
LOAD_DUCK_SQL="${WORK_ROOT}/load_duckdb.sql"
LOAD_CEDAR_SQL="${WORK_ROOT}/load_cedardb.sql"
CEDAR_PORT="${CEDAR_PORT:-55432}"

mkdir -p "${WORK_ROOT}" "${DATA_DIR}" "${QUERY_DIR}" "${RESULT_DIR}" "${CEDAR_DIR}" "${CEDAR_SOCKET_DIR}"

require_cmd() {
  local cmd="$1"
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "Missing required command: ${cmd}" >&2
    exit 1
  fi
}

require_cmd duckdb
require_cmd cedardb
require_cmd psql
require_cmd pg_isready
require_cmd awk
require_cmd sort

write_schema_sql_from_duckdb() {
  : > "${SCHEMA_SQL}"
  for t in lineitem orders customer partsupp supplier part nation region; do
    printf "DROP TABLE IF EXISTS %s;\n" "${t}" >> "${SCHEMA_SQL}"
  done
  printf "\n" >> "${SCHEMA_SQL}"

  for t in "${TABLES[@]}"; do
    printf "CREATE TABLE %s (\n" "${t}" >> "${SCHEMA_SQL}"
    duckdb "${GEN_DB}" -batch -noheader -list -init /dev/null -c \
      "PRAGMA threads=${THREADS}; SELECT '  ' || column_name || ' ' || data_type FROM duckdb_columns() WHERE schema_name='main' AND table_name='${t}' AND internal=false ORDER BY column_index;" \
      | awk 'NR > 1 { print prev "," } { prev = $0 } END { if (NR > 0) print prev }' >> "${SCHEMA_SQL}"
    printf "\n);\n\n" >> "${SCHEMA_SQL}"
  done
}

write_load_sqls() {
  {
    echo "PRAGMA threads=${THREADS};"
    for t in "${TABLES[@]}"; do
      printf "COPY %s FROM '%s/%s.parquet' (FORMAT PARQUET);\n" "${t}" "${DATA_DIR}" "${t}"
    done
  } > "${LOAD_DUCK_SQL}"

  {
    for t in "${TABLES[@]}"; do
      printf "COPY %s FROM '%s/%s.parquet' WITH (FORMAT parquet);\n" "${t}" "${DATA_DIR}" "${t}"
    done
  } > "${LOAD_CEDAR_SQL}"
}

generate_tpch_data() {
  echo "Generating TPCH SF=${SCALE_FACTOR} with DuckDB..."
  local gen_sql="${WORK_ROOT}/generate_tpch.sql"
  cat > "${gen_sql}" <<SQL
INSTALL tpch;
LOAD tpch;
PRAGMA threads=${THREADS};
CALL dbgen(sf=${SCALE_FACTOR});
SQL
  duckdb "${GEN_DB}" < "${gen_sql}" >/dev/null

  echo "Deriving canonical schema from DuckDB catalog..."
  write_schema_sql_from_duckdb

  echo "Exporting Parquet data..."
  local export_sql="${WORK_ROOT}/export_parquet.sql"
  {
    echo "PRAGMA threads=${THREADS};"
    for t in "${TABLES[@]}"; do
      printf "COPY %s TO '%s/%s.parquet' (FORMAT PARQUET);\n" "${t}" "${DATA_DIR}" "${t}"
    done
  } > "${export_sql}"
  duckdb "${GEN_DB}" < "${export_sql}" >/dev/null
}

extract_tpch_queries() {
  echo "Extracting TPCH queries Q${QUERY_START}..Q${QUERY_END}..."
  for q in $(seq "${QUERY_START}" "${QUERY_END}"); do
    local qfile
    qfile="$(printf '%s/q%02d.sql' "${QUERY_DIR}" "${q}")"
    duckdb -batch -noheader -list -init /dev/null -c \
      "INSTALL tpch; LOAD tpch; SELECT query FROM tpch_queries() WHERE query_nr=${q};" > "${qfile}"
    printf "\n;\n" >> "${qfile}"
  done
}

start_cedardb() {
  echo "Starting CedarDB..."
  rm -f "${CEDAR_LOG}"
  cedardb -createdb -address="" -pgSocketDir="${CEDAR_SOCKET_DIR}" -port="${CEDAR_PORT}" "${CEDAR_DIR}/database" > "${CEDAR_LOG}" 2>&1 &
  CEDAR_PID=$!
  for _ in $(seq 1 120); do
    if pg_isready -h "${CEDAR_SOCKET_DIR}" -p "${CEDAR_PORT}" -U postgres >/dev/null 2>&1; then
      return
    fi
    sleep 1
  done
  echo "CedarDB failed to become ready. Log follows:" >&2
  cat "${CEDAR_LOG}" >&2
  exit 1
}

stop_cedardb() {
  if [[ -n "${CEDAR_PID:-}" ]]; then
    kill -INT "${CEDAR_PID}" >/dev/null 2>&1 || true
    wait "${CEDAR_PID}" >/dev/null 2>&1 || true
    unset CEDAR_PID
  fi
}

load_duckdb() {
  echo "Loading DuckDB from shared Parquet exports..."
  rm -f "${DUCK_DB}"
  duckdb "${DUCK_DB}" < "${SCHEMA_SQL}" >/dev/null
  duckdb "${DUCK_DB}" < "${LOAD_DUCK_SQL}" >/dev/null
}

load_cedardb() {
  echo "Loading CedarDB from shared Parquet exports..."
  PGHOST="${CEDAR_SOCKET_DIR}" PGHOSTADDR= psql -p "${CEDAR_PORT}" -U postgres -d postgres -v ON_ERROR_STOP=1 -f "${SCHEMA_SQL}" >/dev/null
  PGHOST="${CEDAR_SOCKET_DIR}" PGHOSTADDR= psql -p "${CEDAR_PORT}" -U postgres -d postgres -v ON_ERROR_STOP=1 -f "${LOAD_CEDAR_SQL}" >/dev/null
}

benchmark_duckdb() {
  echo "Benchmarking DuckDB..."
  : > "${RESULT_DIR}/duckdb.tsv"
  for q in $(seq "${QUERY_START}" "${QUERY_END}"); do
    local qfile start_ns end_ns elapsed_ms
    qfile="$(printf '%s/q%02d.sql' "${QUERY_DIR}" "${q}")"
    start_ns="$(date +%s%N)"
    duckdb "${DUCK_DB}" -init /dev/null -batch < <(printf "PRAGMA threads=%s;\n" "${THREADS}"; cat "${qfile}") >/dev/null
    end_ns="$(date +%s%N)"
    elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
    printf "%d\t%d\n" "${q}" "${elapsed_ms}" >> "${RESULT_DIR}/duckdb.tsv"
    echo "  DuckDB Q${q}: ${elapsed_ms} ms"
  done
}

benchmark_cedardb() {
  echo "Benchmarking CedarDB..."
  : > "${RESULT_DIR}/cedardb.tsv"
  for q in $(seq "${QUERY_START}" "${QUERY_END}"); do
    local qfile start_ns end_ns elapsed_ms
    qfile="$(printf '%s/q%02d.sql' "${QUERY_DIR}" "${q}")"
    start_ns="$(date +%s%N)"
    PGHOST="${CEDAR_SOCKET_DIR}" PGHOSTADDR= psql -p "${CEDAR_PORT}" -U postgres -d postgres -v ON_ERROR_STOP=1 -f "${qfile}" >/dev/null
    end_ns="$(date +%s%N)"
    elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
    printf "%d\t%d\n" "${q}" "${elapsed_ms}" >> "${RESULT_DIR}/cedardb.tsv"
    echo "  CedarDB Q${q}: ${elapsed_ms} ms"
  done
}

geomean_ms() {
  local file="$1"
  awk '{
    if ($2 <= 0) { next }
    sum += log($2)
    n += 1
  } END {
    if (n == 0) { print "nan"; exit 1 }
    printf "%.3f", exp(sum / n)
  }' "${file}"
}

print_summary_table() {
  local duck_geo cedar_geo
  duck_geo="$(geomean_ms "${RESULT_DIR}/duckdb.tsv")"
  cedar_geo="$(geomean_ms "${RESULT_DIR}/cedardb.tsv")"

  local summary="${RESULT_DIR}/summary.md"
  {
    echo "| Query | DuckDB (ms) | CedarDB (ms) | CedarDB / DuckDB |"
    echo "|---:|---:|---:|---:|"
    awk '
      FNR == NR { duck[$1] = $2; next }
      {
        q = $1
        cedar = $2
        d = duck[q]
        ratio = (d > 0 ? cedar / d : 0)
        printf "| Q%d | %d | %d | %.3f |\n", q, d, cedar, ratio
      }
    ' "${RESULT_DIR}/duckdb.tsv" "${RESULT_DIR}/cedardb.tsv" | sort -V
    echo "| Geomean | ${duck_geo} | ${cedar_geo} | $(awk -v c="${cedar_geo}" -v d="${duck_geo}" 'BEGIN { printf "%.3f", c/d }') |"
  } > "${summary}"

  echo
  echo "Benchmark summary:"
  cat "${summary}"
  echo
  echo "Artifacts:"
  echo "  Threads:      ${THREADS}"
  echo "  Data Parquet: ${DATA_DIR}"
  echo "  Queries:      ${QUERY_DIR}"
  echo "  Results:      ${RESULT_DIR}"
}

cleanup() {
  stop_cedardb
  rm -rf "${CEDAR_SOCKET_DIR}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Using ${THREADS} threads (all visible CPUs)."
echo "CedarDB uses its default internal parallel execution."

generate_tpch_data
extract_tpch_queries
write_load_sqls
load_duckdb
start_cedardb
load_cedardb
benchmark_duckdb
benchmark_cedardb
print_summary_table
