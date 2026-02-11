#!/usr/bin/env python3

import argparse
import math
import shutil
import subprocess
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

import duckdb
import psycopg
import snowflake.connector
from snowflake.connector.errors import ProgrammingError

TABLES = [
    "region",
    "nation",
    "part",
    "supplier",
    "partsupp",
    "customer",
    "orders",
    "lineitem",
]

DEFAULT_SCALE_FACTOR = 0.01
QUERY_START = 1
QUERY_END = 22

RUNTIME = ["colima", "nerdctl", "--"]
CEDAR_CONTAINER = "cedardb-tpch"
CEDAR_PORT = 55432
CEDAR_PASSWORD = "cedar"
CLICKHOUSE_CONTAINER = "clickhouse-tpch"
CLICKHOUSE_HTTP_PORT = 8123
CLICKHOUSE_PASSWORD = "clickhouse"

ROOT = Path(__file__).resolve().parent
QUERIES_DIR = ROOT / "queries"
LOG_DIR = ROOT / "tpch_logs"
ARTIFACT_ROOT = ROOT / "tpch_artifacts"
DATA_DIR = ARTIFACT_ROOT / "data_parquet"
RESULT_DIR = ARTIFACT_ROOT / "results"
DUCK_LOG = LOG_DIR / "duckdb.log"
CEDAR_LOG = LOG_DIR / "cedardb.log"
CLICKHOUSE_LOG = LOG_DIR / "clickhouse.log"
REPORT = ROOT / "REPORT.md"
DUCK_TSV = RESULT_DIR / "duckdb.tsv"
CEDAR_TSV = RESULT_DIR / "cedardb.tsv"
CLICKHOUSE_TSV = RESULT_DIR / "clickhouse.tsv"
DATABASE_X_TSV = RESULT_DIR / "database_x.tsv"


def qident(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


def qlit(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def map_type_to_database_x(dtype: str) -> str:
    t = dtype.upper()
    if t.startswith("DECIMAL(") or t.startswith("NUMERIC("):
        return t.replace("DECIMAL", "NUMBER").replace("NUMERIC", "NUMBER")
    if t in {
        "BIGINT",
        "INTEGER",
        "SMALLINT",
        "TINYINT",
        "UBIGINT",
        "UINTEGER",
        "USMALLINT",
        "UTINYINT",
        "HUGEINT",
        "UHUGEINT",
    }:
        return "NUMBER(38,0)"
    if t in {"DOUBLE", "FLOAT", "REAL"}:
        return "DOUBLE"
    if t in {"VARCHAR", "CHAR", "TEXT"}:
        return "VARCHAR"
    if t == "DATE":
        return "DATE"
    if t.startswith("TIMESTAMP"):
        return "TIMESTAMP_NTZ"
    if t == "BOOLEAN":
        return "BOOLEAN"
    return "VARCHAR"


def run_database_x_sql(conn: snowflake.connector.SnowflakeConnection, sql: str) -> None:
    last = None
    for cur in conn.execute_string(sql):
        last = cur
    if last is not None:
        try:
            last.fetchall()
        except ProgrammingError:
            pass


def run_clickhouse_sql(sql: str) -> str:
    req = urllib.request.Request(
        f"http://127.0.0.1:{CLICKHOUSE_HTTP_PORT}/?wait_end_of_query=1&max_threads=8&user=default&password={CLICKHOUSE_PASSWORD}",
        data=sql.encode("utf-8"),
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"ClickHouse HTTP {exc.code}: {body}") from exc


def geomean(values: dict[int, int]) -> float:
    return math.exp(sum(math.log(max(v, 1)) for v in values.values()) / len(values))


def write_tsv(path: Path, times: dict[int, int]) -> None:
    path.write_text(
        "".join(f"{q}\t{times[q]}\n" for q in range(QUERY_START, QUERY_END + 1)),
        encoding="utf-8",
    )


def display_path(path: Path) -> str:
    return str(path.relative_to(ROOT))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale-factor", type=float, default=DEFAULT_SCALE_FACTOR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    scale_factor = args.scale_factor

    print("Preparing directories...")
    if ARTIFACT_ROOT.exists():
        shutil.rmtree(ARTIFACT_ROOT)
    ARTIFACT_ROOT.mkdir(parents=True)
    DATA_DIR.mkdir(parents=True)
    RESULT_DIR.mkdir(parents=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    queries = {
        q: (QUERIES_DIR / f"q{q:02d}.sql").read_text(encoding="utf-8").strip()
        for q in range(QUERY_START, QUERY_END + 1)
    }

    print(f"Generating TPCH data with DuckDB at SF={scale_factor}...")
    gen = duckdb.connect(str(ARTIFACT_ROOT / "tpch_generate.duckdb"))
    gen.execute("INSTALL tpch")
    gen.execute("LOAD tpch")
    gen.execute(f"CALL dbgen(sf={scale_factor})")

    schema: dict[str, list[tuple[str, str]]] = {}
    for table in TABLES:
        schema[table] = gen.execute(
            """
            SELECT column_name, data_type
            FROM duckdb_columns()
            WHERE schema_name='main' AND table_name=? AND internal=false
            ORDER BY column_index
            """,
            [table],
        ).fetchall()

    print(f"Exporting Parquet files to {display_path(DATA_DIR)}...")
    for table in TABLES:
        gen.execute(
            f"COPY {qident(table)} TO {qlit(str(DATA_DIR / (table + '.parquet')))} (FORMAT PARQUET)"
        )

    print("Loading DuckDB...")
    duck = duckdb.connect(str(ARTIFACT_ROOT / "duckdb_tpch.duckdb"))
    duck.execute("PRAGMA threads=8")
    duck.execute("SET enable_logging=true")
    duck.execute("SET logging_storage='memory'")
    for table in TABLES:
        cols = ", ".join(f"{qident(c)} {t}" for c, t in schema[table])
        duck.execute(f"DROP TABLE IF EXISTS {qident(table)}")
        duck.execute(f"CREATE TABLE {qident(table)} ({cols})")
        duck.execute(
            f"COPY {qident(table)} FROM {qlit(str(DATA_DIR / (table + '.parquet')))} (FORMAT PARQUET)"
        )

    print("Starting CedarDB container...")
    subprocess.run(
        RUNTIME + ["rm", "-f", CEDAR_CONTAINER],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    subprocess.run(
        RUNTIME
        + [
            "run",
            "-d",
            "--name",
            CEDAR_CONTAINER,
            "--cpus",
            "8",
            "-p",
            f"{CEDAR_PORT}:5432",
            "-v",
            f"{ARTIFACT_ROOT}:/bench",
            "-e",
            f"CEDAR_PASSWORD={CEDAR_PASSWORD}",
            "docker.io/cedardb/cedardb:latest",
        ],
        check=True,
    )

    cedar = None
    while cedar is None:
        try:
            cedar = psycopg.connect(
                host="127.0.0.1",
                port=CEDAR_PORT,
                user="postgres",
                password=CEDAR_PASSWORD,
                dbname="postgres",
                autocommit=True,
                sslmode="disable",
            )
        except Exception:
            time.sleep(0.5)

    print("Loading CedarDB...")
    with cedar.cursor() as cur:
        for table in TABLES:
            cols = ", ".join(f"{qident(c)} {t}" for c, t in schema[table])
            cur.execute(f"DROP TABLE IF EXISTS {qident(table)}")
            cur.execute(f"CREATE TABLE {qident(table)} ({cols})")
            cur.execute(
                f"COPY {qident(table)} FROM {qlit('/bench/data_parquet/' + table + '.parquet')} WITH (FORMAT parquet)"
            )

    print("Starting ClickHouse container...")
    subprocess.run(
        RUNTIME + ["rm", "-f", CLICKHOUSE_CONTAINER],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    subprocess.run(
        RUNTIME
        + [
            "run",
            "-d",
            "--name",
            CLICKHOUSE_CONTAINER,
            "--platform",
            "linux/arm64",
            "--cpus",
            "8",
            "-p",
            f"{CLICKHOUSE_HTTP_PORT}:8123",
            "-v",
            f"{ARTIFACT_ROOT}:/bench",
            "-e",
            f"CLICKHOUSE_PASSWORD={CLICKHOUSE_PASSWORD}",
            "docker.io/clickhouse/clickhouse-server:latest",
        ],
        check=True,
    )

    while True:
        try:
            run_clickhouse_sql("SELECT 1")
            break
        except Exception:
            time.sleep(0.5)

    print("Loading ClickHouse...")
    subprocess.run(
        RUNTIME
        + [
            "exec",
            CLICKHOUSE_CONTAINER,
            "sh",
            "-lc",
            "mkdir -p /var/lib/clickhouse/user_files/data_parquet && cp /bench/data_parquet/*.parquet /var/lib/clickhouse/user_files/data_parquet/",
        ],
        check=True,
    )
    for table in TABLES:
        run_clickhouse_sql(f"DROP TABLE IF EXISTS {table}")
        run_clickhouse_sql(
            f"""
            CREATE TABLE {table}
            ENGINE = MergeTree
            ORDER BY tuple()
            AS SELECT *
            FROM file('data_parquet/{table}.parquet', Parquet)
            """
        )

    print("Connecting to Database X...")
    database_x_cfg = tomllib.loads(
        (
            Path.home()
            / "Library"
            / "Application Support"
            / "snowflake"
            / "config.toml"
        ).read_text(encoding="utf-8")
    )["connections"]["fivetran"]
    database_x = snowflake.connector.connect(**database_x_cfg)
    database_x.autocommit(False)
    database_x_cur = database_x.cursor()

    print("Loading Database X...")
    database_x_cur.execute("CREATE OR REPLACE TEMPORARY STAGE tpch_parquet_stage")
    for table in TABLES:
        cols = ", ".join(f"{c} {map_type_to_database_x(t)}" for c, t in schema[table])
        database_x_cur.execute(f"CREATE OR REPLACE TABLE {table} ({cols})")
        parquet_file = (DATA_DIR / f"{table}.parquet").resolve().as_posix()
        stage_path = f"@tpch_parquet_stage/{table}"
        database_x_cur.execute(f"REMOVE {stage_path}")
        database_x_cur.execute(
            f"PUT {qlit('file://' + parquet_file)} {stage_path} AUTO_COMPRESS=FALSE OVERWRITE=TRUE"
        )
        database_x_cur.execute(
            f"""
            COPY INTO {table}
            FROM {stage_path}
            FILE_FORMAT = (TYPE = PARQUET)
            MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
            PURGE = TRUE
            """
        )
        database_x.commit()

    gen.close()

    print("Benchmarking DuckDB...")
    duck_times: dict[int, int] = {}
    for q in range(QUERY_START, QUERY_END + 1):
        start = time.perf_counter_ns()
        duck.execute(queries[q]).fetchall()
        duck_times[q] = (time.perf_counter_ns() - start) // 1_000_000
        print(f"  DuckDB Q{q}: {duck_times[q]} ms")

    print("Benchmarking CedarDB...")
    cedar_times: dict[int, int] = {}
    for q in range(QUERY_START, QUERY_END + 1):
        start = time.perf_counter_ns()
        with cedar.cursor() as cur:
            cur.execute(queries[q])
            cur.fetchall()
        cedar_times[q] = (time.perf_counter_ns() - start) // 1_000_000
        print(f"  CedarDB Q{q}: {cedar_times[q]} ms")

    print("Benchmarking ClickHouse...")
    clickhouse_times: dict[int, int] = {}
    for q in range(QUERY_START, QUERY_END + 1):
        start = time.perf_counter_ns()
        run_clickhouse_sql(queries[q])
        clickhouse_times[q] = (time.perf_counter_ns() - start) // 1_000_000
        print(f"  ClickHouse Q{q}: {clickhouse_times[q]} ms")

    print("Benchmarking Database X...")
    database_x_times: dict[int, int] = {}
    for q in range(QUERY_START, QUERY_END + 1):
        start = time.perf_counter_ns()
        run_database_x_sql(database_x, queries[q])
        database_x_times[q] = (time.perf_counter_ns() - start) // 1_000_000
        print(f"  Database X Q{q}: {database_x_times[q]} ms")

    write_tsv(DUCK_TSV, duck_times)
    write_tsv(CEDAR_TSV, cedar_times)
    write_tsv(CLICKHOUSE_TSV, clickhouse_times)
    write_tsv(DATABASE_X_TSV, database_x_times)

    duck_geo = geomean(duck_times)
    cedar_geo = geomean(cedar_times)
    clickhouse_geo = geomean(clickhouse_times)
    database_x_geo = geomean(database_x_times)
    lines = [
        f"# TPC-H SF{scale_factor} Benchmark Report (DuckDB vs CedarDB vs ClickHouse vs Database X)",
        "",
        "## What Was Done",
        f"1. Generated TPC-H data in host DuckDB at SF={scale_factor}.",
        f"2. Wrote Parquet files to `{display_path(DATA_DIR)}` in the current working directory.",
        "3. Loaded host DuckDB, containerized CedarDB, and containerized ClickHouse from the same Parquet files.",
        "4. Loaded Database X from the same Parquet files via `PUT` + `COPY INTO` using connection `fivetran`.",
        "5. Ran Q1..Q22 once per engine using the same SQL files in `queries/`.",
        "",
        "## Results",
        "| Query | DuckDB (ms) | CedarDB (ms) | ClickHouse (ms) | Database X (ms) |",
        "|---:|---:|---:|---:|---:|",
    ]
    for q in range(QUERY_START, QUERY_END + 1):
        d = duck_times[q]
        c = cedar_times[q]
        h = clickhouse_times[q]
        s = database_x_times[q]
        lines.append(f"| Q{q} | {d} | {c} | {h} | {s} |")
    lines.append(
        f"| Geomean | {duck_geo:.3f} | {cedar_geo:.3f} | {clickhouse_geo:.3f} | {database_x_geo:.3f} |"
    )
    lines += [
        "",
        "## Artifacts",
        f"- DuckDB timings: `{display_path(DUCK_TSV)}`",
        f"- CedarDB timings: `{display_path(CEDAR_TSV)}`",
        f"- ClickHouse timings: `{display_path(CLICKHOUSE_TSV)}`",
        f"- Database X timings: `{display_path(DATABASE_X_TSV)}`",
        f"- Query files: `{display_path(QUERIES_DIR)}`",
        f"- Parquet data: `{display_path(DATA_DIR)}`",
        f"- CedarDB log: `{display_path(CEDAR_LOG)}`",
        f"- ClickHouse log: `{display_path(CLICKHOUSE_LOG)}`",
        f"- DuckDB log: `{display_path(DUCK_LOG)}`",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    duck_log_rows = duck.execute(
        """
        SELECT timestamp, type, log_level, message
        FROM duckdb_logs()
        ORDER BY timestamp
        """
    ).fetchall()
    DUCK_LOG.write_text(
        "".join(f"{ts}\t{typ}\t{lvl}\t{msg}\n" for ts, typ, lvl, msg in duck_log_rows),
        encoding="utf-8",
    )

    for table in TABLES:
        database_x_cur.execute(f"DROP TABLE IF EXISTS {table}")
    database_x.commit()
    database_x_cur.close()
    database_x.close()
    cedar.close()
    duck.close()

    logs = subprocess.run(
        RUNTIME + ["logs", CEDAR_CONTAINER],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ).stdout
    CEDAR_LOG.write_text(logs, encoding="utf-8")
    subprocess.run(
        RUNTIME + ["rm", "-f", CEDAR_CONTAINER],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    clickhouse_logs = subprocess.run(
        RUNTIME + ["logs", CLICKHOUSE_CONTAINER],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ).stdout
    CLICKHOUSE_LOG.write_text(clickhouse_logs, encoding="utf-8")
    subprocess.run(
        RUNTIME + ["rm", "-f", CLICKHOUSE_CONTAINER],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    print(f"\nReport: {display_path(REPORT)}")
    print(f"CedarDB log: {display_path(CEDAR_LOG)}")
    print(f"ClickHouse log: {display_path(CLICKHOUSE_LOG)}")
    print(f"DuckDB log: {display_path(DUCK_LOG)}")


if __name__ == "__main__":
    main()
