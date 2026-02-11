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
| Q1 | 233 | 186 | 594 | 2161 |
| Q2 | 50 | 68 | 522 | 2264 |
| Q3 | 114 | 182 | 798 | 1667 |
| Q4 | 113 | 138 | 330 | 997 |
| Q5 | 114 | 159 | 101895 | 1703 |
| Q6 | 27 | 14 | 1047 | 338 |
| Q7 | 107 | 191 | 3705 | 912 |
| Q8 | 154 | 81 | 1335 | 1126 |
| Q9 | 531 | 467 | 2345 | 1864 |
| Q10 | 237 | 189 | 718 | 1672 |
| Q11 | 31 | 74 | 321 | 659 |
| Q12 | 73 | 65 | 827 | 614 |
| Q13 | 456 | 689 | 786 | 1843 |
| Q14 | 67 | 35 | 398 | 409 |
| Q15 | 50 | 49 | 410 | 734 |
| Q16 | 75 | 232 | 134 | 1202 |
| Q17 | 104 | 96 | 1372 | 511 |
| Q18 | 246 | 160 | 423 | 1956 |
| Q19 | 146 | 96 | 583 | 484 |
| Q20 | 70 | 50 | 285 | 683 |
| Q21 | 376 | 316 | 3377 | 1290 |
| Q22 | 72 | 73 | 108 | 430 |
| Geomean | 113.918 | 115.002 | 816.751 | 986.334 |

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
