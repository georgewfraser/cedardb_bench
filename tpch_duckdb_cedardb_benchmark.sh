#!/usr/bin/env bash
set -euo pipefail

# End-to-end benchmark:
# 1) Generate TPCH data with DuckDB tpch extension at scale factor SF.
# 2) Export CSV once.
# 3) Load the same CSV files into DuckDB and CedarDB.
# 4) Run TPCH queries Q1..Q22 on both.
# 5) Print per-query runtime table and geomean.

SCALE_FACTOR="${SCALE_FACTOR:-10}"
WORK_ROOT="${WORK_ROOT:-$PWD/tpch_sf${SCALE_FACTOR}}"
THREADS="${THREADS:-$(nproc 2>/dev/null || echo 4)}"

TABLES=(region nation part supplier partsupp customer orders lineitem)
QUERY_START=1
QUERY_END=22

GEN_DB="${WORK_ROOT}/tpch_generate.duckdb"
DUCK_DB="${WORK_ROOT}/duckdb_tpch_sf${SCALE_FACTOR}.duckdb"
DATA_DIR="${WORK_ROOT}/data_csv"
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

write_schema_sql() {
  cat > "${SCHEMA_SQL}" <<'SQL'
DROP TABLE IF EXISTS lineitem;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customer;
DROP TABLE IF EXISTS partsupp;
DROP TABLE IF EXISTS supplier;
DROP TABLE IF EXISTS part;
DROP TABLE IF EXISTS nation;
DROP TABLE IF EXISTS region;

CREATE TABLE region (
  r_regionkey INTEGER,
  r_name VARCHAR,
  r_comment VARCHAR
);

CREATE TABLE nation (
  n_nationkey INTEGER,
  n_name VARCHAR,
  n_regionkey INTEGER,
  n_comment VARCHAR
);

CREATE TABLE part (
  p_partkey INTEGER,
  p_name VARCHAR,
  p_mfgr VARCHAR,
  p_brand VARCHAR,
  p_type VARCHAR,
  p_size INTEGER,
  p_container VARCHAR,
  p_retailprice DECIMAL(15,2),
  p_comment VARCHAR
);

CREATE TABLE supplier (
  s_suppkey INTEGER,
  s_name VARCHAR,
  s_address VARCHAR,
  s_nationkey INTEGER,
  s_phone VARCHAR,
  s_acctbal DECIMAL(15,2),
  s_comment VARCHAR
);

CREATE TABLE partsupp (
  ps_partkey INTEGER,
  ps_suppkey INTEGER,
  ps_availqty INTEGER,
  ps_supplycost DECIMAL(15,2),
  ps_comment VARCHAR
);

CREATE TABLE customer (
  c_custkey INTEGER,
  c_name VARCHAR,
  c_address VARCHAR,
  c_nationkey INTEGER,
  c_phone VARCHAR,
  c_acctbal DECIMAL(15,2),
  c_mktsegment VARCHAR,
  c_comment VARCHAR
);

CREATE TABLE orders (
  o_orderkey INTEGER,
  o_custkey INTEGER,
  o_orderstatus VARCHAR,
  o_totalprice DECIMAL(15,2),
  o_orderdate DATE,
  o_orderpriority VARCHAR,
  o_clerk VARCHAR,
  o_shippriority INTEGER,
  o_comment VARCHAR
);

CREATE TABLE lineitem (
  l_orderkey INTEGER,
  l_partkey INTEGER,
  l_suppkey INTEGER,
  l_linenumber INTEGER,
  l_quantity DECIMAL(15,2),
  l_extendedprice DECIMAL(15,2),
  l_discount DECIMAL(15,2),
  l_tax DECIMAL(15,2),
  l_returnflag VARCHAR,
  l_linestatus VARCHAR,
  l_shipdate DATE,
  l_commitdate DATE,
  l_receiptdate DATE,
  l_shipinstruct VARCHAR,
  l_shipmode VARCHAR,
  l_comment VARCHAR
);
SQL
}

write_load_sqls() {
  : > "${LOAD_DUCK_SQL}"
  : > "${LOAD_CEDAR_SQL}"
  for t in "${TABLES[@]}"; do
    printf "COPY %s FROM '%s/%s.csv' (FORMAT CSV, HEADER TRUE);\n" "${t}" "${DATA_DIR}" "${t}" >> "${LOAD_DUCK_SQL}"
    printf "\\copy %s FROM '%s/%s.csv' WITH (FORMAT csv, HEADER true)\n" "${t}" "${DATA_DIR}" "${t}" >> "${LOAD_CEDAR_SQL}"
  done
}

generate_tpch_data() {
  echo "Generating TPCH SF=${SCALE_FACTOR} with DuckDB and exporting CSV..."
  local gen_sql="${WORK_ROOT}/generate_tpch.sql"
  cat > "${gen_sql}" <<SQL
INSTALL tpch;
LOAD tpch;
PRAGMA threads=${THREADS};
CALL dbgen(sf=${SCALE_FACTOR});
COPY region TO '${DATA_DIR}/region.csv' (FORMAT CSV, HEADER TRUE);
COPY nation TO '${DATA_DIR}/nation.csv' (FORMAT CSV, HEADER TRUE);
COPY part TO '${DATA_DIR}/part.csv' (FORMAT CSV, HEADER TRUE);
COPY supplier TO '${DATA_DIR}/supplier.csv' (FORMAT CSV, HEADER TRUE);
COPY partsupp TO '${DATA_DIR}/partsupp.csv' (FORMAT CSV, HEADER TRUE);
COPY customer TO '${DATA_DIR}/customer.csv' (FORMAT CSV, HEADER TRUE);
COPY orders TO '${DATA_DIR}/orders.csv' (FORMAT CSV, HEADER TRUE);
COPY lineitem TO '${DATA_DIR}/lineitem.csv' (FORMAT CSV, HEADER TRUE);
SQL
  duckdb "${GEN_DB}" < "${gen_sql}" >/dev/null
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
  echo "Loading DuckDB from shared CSV exports..."
  rm -f "${DUCK_DB}"
  duckdb "${DUCK_DB}" < "${SCHEMA_SQL}" >/dev/null
  duckdb "${DUCK_DB}" < "${LOAD_DUCK_SQL}" >/dev/null
}

load_cedardb() {
  echo "Loading CedarDB from shared CSV exports..."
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
    duckdb "${DUCK_DB}" -init /dev/null -batch < "${qfile}" >/dev/null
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
  echo "  Data CSV: ${DATA_DIR}"
  echo "  Queries:  ${QUERY_DIR}"
  echo "  Results:  ${RESULT_DIR}"
}

cleanup() {
  stop_cedardb
  rm -rf "${CEDAR_SOCKET_DIR}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

write_schema_sql
write_load_sqls
generate_tpch_data
extract_tpch_queries
load_duckdb
start_cedardb
load_cedardb
benchmark_duckdb
benchmark_cedardb
print_summary_table
