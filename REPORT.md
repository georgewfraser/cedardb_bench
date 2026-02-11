# TPC-H SF10.0 Benchmark Report (DuckDB vs CedarDB vs ClickHouse vs Database X)

## What Was Done
1. Generated TPC-H data in host DuckDB at SF=10.0.
2. Wrote Parquet files to `tpch_artifacts/data_parquet` in the current working directory.
3. Loaded and benchmarked DuckDB through `duckdb_server.py` in a linux/arm64 container with 8 CPUs.
4. Loaded and benchmarked CedarDB and ClickHouse in linux/arm64 containers with 8 CPUs.
5. Loaded and benchmarked Database X from the same Parquet files; staged files persist per scale factor to skip repeated PUTs.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | ClickHouse (ms) | Database X (ms) |
|---:|---:|---:|---:|---:|
| Q1 | 258 | 151 | 641 | 1147 |
| Q2 | 48 | 37 | 475 | 739 |
| Q3 | 131 | 143 | 776 | 761 |
| Q4 | 143 | 119 | 340 | 929 |
| Q5 | 140 | 181 | 139146 | 1251 |
| Q6 | 33 | 13 | 3919 | 292 |
| Q7 | 114 | 155 | 12914 | 854 |
| Q8 | 170 | 76 | 4196 | 749 |
| Q9 | 471 | 456 | 5785 | 1210 |
| Q10 | 190 | 189 | 1588 | 1093 |
| Q11 | 32 | 74 | 292 | 459 |
| Q12 | 78 | 95 | 1502 | 534 |
| Q13 | 476 | 689 | 1123 | 1603 |
| Q14 | 65 | 65 | 610 | 430 |
| Q15 | 52 | 49 | 468 | 739 |
| Q16 | 77 | 219 | 165 | 1186 |
| Q17 | 105 | 94 | 1551 | 453 |
| Q18 | 251 | 167 | 625 | 1426 |
| Q19 | 145 | 111 | 1109 | 444 |
| Q20 | 72 | 49 | 301 | 633 |
| Q21 | 369 | 307 | 3402 | 1042 |
| Q22 | 69 | 70 | 123 | 379 |
| Geomean | 118.291 | 112.774 | 1211.829 | 753.323 |

## Artifacts
- DuckDB timings: `tpch_artifacts/results/duckdb.tsv`
- CedarDB timings: `tpch_artifacts/results/cedardb.tsv`
- ClickHouse timings: `tpch_artifacts/results/clickhouse.tsv`
- Database X timings: `tpch_artifacts/results/database_x.tsv`
- Query files: `queries`
- Parquet data: `tpch_artifacts/data_parquet`
- DuckDB log: `tpch_logs/duckdb.log`
- CedarDB log: `tpch_logs/cedardb.log`
- ClickHouse log: `tpch_logs/clickhouse.log`
