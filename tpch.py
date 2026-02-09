#!/usr/bin/env python3

import math
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import duckdb
import psycopg

SCALE_FACTOR = 10
THREADS = os.cpu_count() or 1
QUERY_START = 1
QUERY_END = 22

WORK_ROOT = Path('/tmp/tpch_py_sf10')
DATA_DIR = WORK_ROOT / 'data_parquet'
QUERY_DIR = WORK_ROOT / 'queries'
RESULT_DIR = WORK_ROOT / 'results'
GEN_DB = WORK_ROOT / 'tpch_generate.duckdb'
DUCK_DB = WORK_ROOT / 'duckdb_tpch.duckdb'
CEDAR_DIR = WORK_ROOT / 'cedardb_data'
CEDAR_SOCKET_DIR = Path('/tmp/cedardb_tpch_socket')
CEDAR_LOG = WORK_ROOT / 'cedardb.log'
CEDAR_PORT = 55432

HOST_REPORT = Path('/out/report/REPORT.md')
HOST_CEDAR_LOG = Path('/out/logs/cedardb.log')
HOST_DUCK_LOG = Path('/out/logs/duckdb.log')

TABLES = [
    'region',
    'nation',
    'part',
    'supplier',
    'partsupp',
    'customer',
    'orders',
    'lineitem',
]


def qident(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


def qlit(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


for p in [WORK_ROOT, DATA_DIR, QUERY_DIR, RESULT_DIR, CEDAR_DIR, CEDAR_SOCKET_DIR]:
    p.mkdir(parents=True, exist_ok=True)

if GEN_DB.exists():
    GEN_DB.unlink()
if DUCK_DB.exists():
    DUCK_DB.unlink()
if CEDAR_LOG.exists():
    CEDAR_LOG.unlink()

print('Generating TPCH data with DuckDB at SF=10...')
gen = duckdb.connect(str(GEN_DB))
gen.execute(f'PRAGMA threads={THREADS}')
gen.execute("SET enable_logging=true")
gen.execute("SET logging_storage='memory'")
gen.execute('INSTALL tpch')
gen.execute('LOAD tpch')
gen.execute(f'CALL dbgen(sf={SCALE_FACTOR})')

schema = {}
for t in TABLES:
    rows = gen.execute(
        """
        SELECT column_name, data_type
        FROM duckdb_columns()
        WHERE schema_name='main' AND table_name=? AND internal=false
        ORDER BY column_index
        """,
        [t],
    ).fetchall()
    schema[t] = rows

print('Exporting Parquet data...')
for t in TABLES:
    gen.execute(f"COPY {qident(t)} TO {qlit(str(DATA_DIR / (t + '.parquet')))} (FORMAT PARQUET)")

queries = {
    int(q): sql
    for q, sql in gen.execute(
        f"SELECT query_nr, query FROM tpch_queries() WHERE query_nr BETWEEN {QUERY_START} AND {QUERY_END} ORDER BY query_nr"
    ).fetchall()
}
for q, sql_text in queries.items():
    (QUERY_DIR / f'q{q:02d}.sql').write_text(sql_text.strip() + '\n', encoding='utf-8')

gen.close()

print('Loading DuckDB from Parquet with one persistent connection...')
duck = duckdb.connect(str(DUCK_DB))
duck.execute(f'PRAGMA threads={THREADS}')
duck.execute("SET enable_logging=true")
duck.execute("SET logging_storage='memory'")
for t in TABLES:
    duck.execute(f'DROP TABLE IF EXISTS {qident(t)}')
    cols = ', '.join([f"{qident(c)} {d}" for c, d in schema[t]])
    duck.execute(f'CREATE TABLE {qident(t)} ({cols})')
    duck.execute(f"COPY {qident(t)} FROM {qlit(str(DATA_DIR / (t + '.parquet')))} (FORMAT PARQUET)")

print('Starting CedarDB...')
logf = CEDAR_LOG.open('w', encoding='utf-8')
cedar_proc = subprocess.Popen(
    [
        'cedardb',
        '-createdb',
        '-address=',
        f'-pgSocketDir={CEDAR_SOCKET_DIR}',
        f'-port={CEDAR_PORT}',
        str(CEDAR_DIR / 'database'),
    ],
    stdout=logf,
    stderr=subprocess.STDOUT,
    text=True,
)

cedar = None
while cedar is None:
    try:
        cedar = psycopg.connect(
            host=str(CEDAR_SOCKET_DIR),
            port=CEDAR_PORT,
            user='postgres',
            dbname='postgres',
            autocommit=True,
        )
    except Exception:
        time.sleep(0.5)

print('Loading CedarDB from Parquet with one persistent connection...')
with cedar.cursor() as cur:
    for t in TABLES:
        cur.execute(f'DROP TABLE IF EXISTS {qident(t)}')
        cols = ', '.join([f"{qident(c)} {d}" for c, d in schema[t]])
        cur.execute(f'CREATE TABLE {qident(t)} ({cols})')
        cur.execute(f"COPY {qident(t)} FROM {qlit(str(DATA_DIR / (t + '.parquet')))} WITH (FORMAT parquet)")

print('Benchmarking DuckDB...')
duck_times = {}
for q in range(QUERY_START, QUERY_END + 1):
    start = time.perf_counter_ns()
    duck.execute(queries[q]).fetchall()
    ms = (time.perf_counter_ns() - start) // 1_000_000
    duck_times[q] = ms
    print(f'  DuckDB Q{q}: {ms} ms')

print('Benchmarking CedarDB...')
cedar_times = {}
for q in range(QUERY_START, QUERY_END + 1):
    start = time.perf_counter_ns()
    with cedar.cursor() as cur:
        cur.execute(queries[q])
        cur.fetchall()
    ms = (time.perf_counter_ns() - start) // 1_000_000
    cedar_times[q] = ms
    print(f'  CedarDB Q{q}: {ms} ms')

(RESULT_DIR / 'duckdb.tsv').write_text(
    ''.join([f"{q}\t{duck_times[q]}\n" for q in range(QUERY_START, QUERY_END + 1)]),
    encoding='utf-8',
)
(RESULT_DIR / 'cedardb.tsv').write_text(
    ''.join([f"{q}\t{cedar_times[q]}\n" for q in range(QUERY_START, QUERY_END + 1)]),
    encoding='utf-8',
)

lines = [
    '# TPC-H SF10 Benchmark Report (DuckDB vs CedarDB)',
    '',
    '## What Was Done',
    '1. Generated TPCH SF=10 in DuckDB.',
    '2. Exported shared Parquet data under /tmp inside the container.',
    '3. Loaded DuckDB and CedarDB from that same Parquet set.',
    '4. Ran Q1..Q22 with one persistent DuckDB connection and one persistent CedarDB connection.',
    '',
    '## Results',
    '| Query | DuckDB (ms) | CedarDB (ms) | CedarDB / DuckDB |',
    '|---:|---:|---:|---:|',
]

for q in range(QUERY_START, QUERY_END + 1):
    d = duck_times[q]
    c = cedar_times[q]
    lines.append(f'| Q{q} | {d} | {c} | {c / d:.3f} |')

duck_geo = math.exp(sum(math.log(v) for v in duck_times.values() if v > 0) / len(duck_times))
cedar_geo = math.exp(sum(math.log(v) for v in cedar_times.values() if v > 0) / len(cedar_times))
lines.append(f'| Geomean | {duck_geo:.3f} | {cedar_geo:.3f} | {cedar_geo / duck_geo:.3f} |')
lines += [
    '',
    '## Artifacts',
    '- DuckDB timings: `/tmp/tpch_py_sf10/results/duckdb.tsv`',
    '- CedarDB timings: `/tmp/tpch_py_sf10/results/cedardb.tsv`',
    '- Query files: `/tmp/tpch_py_sf10/queries`',
    '- Parquet data: `/tmp/tpch_py_sf10/data_parquet`',
]

HOST_DUCK_LOG.parent.mkdir(parents=True, exist_ok=True)
duck_log_rows = duck.execute(
    """
    SELECT timestamp, type, log_level, message
    FROM duckdb_logs()
    ORDER BY timestamp
    """
).fetchall()
HOST_DUCK_LOG.write_text(
    ''.join([f"{ts}\t{typ}\t{lvl}\t{msg}\n" for ts, typ, lvl, msg in duck_log_rows]),
    encoding='utf-8',
)
HOST_REPORT.parent.mkdir(parents=True, exist_ok=True)
HOST_REPORT.write_text('\n'.join(lines) + '\n', encoding='utf-8')

duck.close()
cedar.close()
cedar_proc.send_signal(signal.SIGINT)
cedar_proc.wait(timeout=30)
logf.close()

HOST_CEDAR_LOG.parent.mkdir(parents=True, exist_ok=True)
shutil.copy(CEDAR_LOG, HOST_CEDAR_LOG)
print(f'\nReport: {HOST_REPORT}')
print(f'CedarDB log: {HOST_CEDAR_LOG}')
print(f'DuckDB log: {HOST_DUCK_LOG}')
