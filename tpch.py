#!/usr/bin/env python3

import math
import os
import shutil
import subprocess
import time
import tomllib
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

SCALE_FACTOR = 0.01
QUERY_START = 1
QUERY_END = 22
SNOWFLAKE_CONNECTION = "fivetran"
SNOWFLAKE_BATCH_SIZE = 1000

RUNTIME = ["colima", "nerdctl", "--"]
CEDAR_IMAGE = "docker.io/cedardb/cedardb:latest"
CEDAR_CONTAINER = "cedardb-tpch"
CEDAR_PORT = 55432
CEDAR_PASSWORD = "cedar"

ROOT = Path(__file__).resolve().parent
QUERIES_DIR = ROOT / "queries"
LOG_DIR = ROOT / "tpch_logs"
ARTIFACT_ROOT = ROOT / "tpch_artifacts" / "sf0_01"
DATA_DIR = ARTIFACT_ROOT / "data_parquet"
RESULT_DIR = ARTIFACT_ROOT / "results"
GEN_DB = ARTIFACT_ROOT / "tpch_generate.duckdb"
DUCK_DB = ARTIFACT_ROOT / "duckdb_tpch.duckdb"
DUCK_LOG = LOG_DIR / "duckdb_sf0.01.log"
CEDAR_LOG = LOG_DIR / "cedardb_sf0.01.log"
REPORT = ROOT / "REPORT.md"
DUCK_TSV = RESULT_DIR / "duckdb.tsv"
CEDAR_TSV = RESULT_DIR / "cedardb.tsv"
SNOW_TSV = RESULT_DIR / "snowflake.tsv"


def qident(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


def qlit(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def map_type_to_snowflake(dtype: str) -> str:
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


def run_snowflake_sql(conn: snowflake.connector.SnowflakeConnection, sql: str) -> None:
    last = None
    for cur in conn.execute_string(sql):
        last = cur
    if last is not None:
        try:
            last.fetchall()
        except ProgrammingError:
            pass


def geomean(values: dict[int, int]) -> float:
    return math.exp(sum(math.log(max(v, 1)) for v in values.values()) / len(values))


def ratio(a: float, b: float) -> str:
    if b == 0:
        return "inf"
    return f"{a / b:.3f}"


def write_tsv(path: Path, times: dict[int, int]) -> None:
    path.write_text(
        "".join(f"{q}\t{times[q]}\n" for q in range(QUERY_START, QUERY_END + 1)),
        encoding="utf-8",
    )


def main() -> None:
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

    print(f"Generating TPCH data with DuckDB at SF={SCALE_FACTOR}...")
    gen = duckdb.connect(str(GEN_DB))
    gen.execute(f"PRAGMA threads={max(1, (os.cpu_count() or 1))}")
    gen.execute("INSTALL tpch")
    gen.execute("LOAD tpch")
    gen.execute(f"CALL dbgen(sf={SCALE_FACTOR})")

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

    print(f"Exporting Parquet files to {DATA_DIR}...")
    for table in TABLES:
        gen.execute(f"COPY {qident(table)} TO {qlit(str(DATA_DIR / (table + '.parquet')))} (FORMAT PARQUET)")

    print("Loading DuckDB...")
    duck = duckdb.connect(str(DUCK_DB))
    duck.execute("SET enable_logging=true")
    duck.execute("SET logging_storage='memory'")
    for table in TABLES:
        cols = ", ".join(f"{qident(c)} {t}" for c, t in schema[table])
        duck.execute(f"DROP TABLE IF EXISTS {qident(table)}")
        duck.execute(f"CREATE TABLE {qident(table)} ({cols})")
        duck.execute(f"COPY {qident(table)} FROM {qlit(str(DATA_DIR / (table + '.parquet')))} (FORMAT PARQUET)")

    print("Starting CedarDB container...")
    subprocess.run(RUNTIME + ["rm", "-f", CEDAR_CONTAINER], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    subprocess.run(
        RUNTIME
        + [
            "run",
            "-d",
            "--name",
            CEDAR_CONTAINER,
            "-p",
            f"{CEDAR_PORT}:5432",
            "-v",
            f"{ARTIFACT_ROOT}:/bench",
            "-e",
            f"CEDAR_PASSWORD={CEDAR_PASSWORD}",
            CEDAR_IMAGE,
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
            cur.execute(f"COPY {qident(table)} FROM {qlit('/bench/data_parquet/' + table + '.parquet')} WITH (FORMAT parquet)")

    print("Connecting to Snowflake...")
    snow_cfg = tomllib.loads(
        (Path.home() / "Library" / "Application Support" / "snowflake" / "config.toml").read_text(encoding="utf-8")
    )["connections"][SNOWFLAKE_CONNECTION]
    snow = snowflake.connector.connect(**snow_cfg)
    snow.autocommit(False)
    snow_cur = snow.cursor()

    print("Loading Snowflake...")
    for table in TABLES:
        cols = ", ".join(f"{c} {map_type_to_snowflake(t)}" for c, t in schema[table])
        snow_cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {table} ({cols})")
        source = gen.execute(f"SELECT * FROM {qident(table)}")
        insert_sql = f"INSERT INTO {table} VALUES ({', '.join(['%s'] * len(schema[table]))})"
        while True:
            batch = source.fetchmany(SNOWFLAKE_BATCH_SIZE)
            if not batch:
                break
            snow_cur.executemany(insert_sql, batch)
        snow.commit()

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

    print("Benchmarking Snowflake...")
    snow_times: dict[int, int] = {}
    for q in range(QUERY_START, QUERY_END + 1):
        start = time.perf_counter_ns()
        run_snowflake_sql(snow, queries[q])
        snow_times[q] = (time.perf_counter_ns() - start) // 1_000_000
        print(f"  Snowflake Q{q}: {snow_times[q]} ms")

    write_tsv(DUCK_TSV, duck_times)
    write_tsv(CEDAR_TSV, cedar_times)
    write_tsv(SNOW_TSV, snow_times)

    duck_geo = geomean(duck_times)
    cedar_geo = geomean(cedar_times)
    snow_geo = geomean(snow_times)

    lines = [
        "# TPC-H SF0.01 Benchmark Report (DuckDB vs CedarDB vs Snowflake)",
        "",
        "## What Was Done",
        "1. Generated TPC-H data in host DuckDB at SF=0.01.",
        f"2. Wrote Parquet files to `{DATA_DIR}` in the current working directory.",
        "3. Loaded host DuckDB and containerized CedarDB from the same Parquet files.",
        "4. Loaded Snowflake via `snowflake-connector-python` using connection `fivetran`.",
        "5. Ran Q1..Q22 once per engine.",
        "",
        "## Results",
        "| Query | DuckDB (ms) | CedarDB (ms) | Snowflake (ms) | CedarDB / DuckDB | Snowflake / DuckDB |",
        "|---:|---:|---:|---:|---:|---:|",
    ]

    for q in range(QUERY_START, QUERY_END + 1):
        d = duck_times[q]
        c = cedar_times[q]
        s = snow_times[q]
        lines.append(f"| Q{q} | {d} | {c} | {s} | {ratio(c, d)} | {ratio(s, d)} |")

    lines.append(
        f"| Geomean | {duck_geo:.3f} | {cedar_geo:.3f} | {snow_geo:.3f} | {ratio(cedar_geo, duck_geo)} | {ratio(snow_geo, duck_geo)} |"
    )
    lines += [
        "",
        "## Artifacts",
        f"- DuckDB timings: `{DUCK_TSV}`",
        f"- CedarDB timings: `{CEDAR_TSV}`",
        f"- Snowflake timings: `{SNOW_TSV}`",
        f"- Query files: `{QUERIES_DIR}`",
        f"- Parquet data: `{DATA_DIR}`",
        f"- CedarDB log: `{CEDAR_LOG}`",
        f"- DuckDB log: `{DUCK_LOG}`",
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

    snow_cur.close()
    snow.close()
    cedar.close()
    duck.close()

    logs = subprocess.run(
        RUNTIME + ["logs", CEDAR_CONTAINER],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ).stdout
    CEDAR_LOG.write_text(logs, encoding="utf-8")
    subprocess.run(RUNTIME + ["rm", "-f", CEDAR_CONTAINER], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    print(f"\nReport: {REPORT}")
    print(f"CedarDB log: {CEDAR_LOG}")
    print(f"DuckDB log: {DUCK_LOG}")


if __name__ == "__main__":
    main()
