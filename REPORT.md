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
| Q1 | 223 | 145 | 573 | 1177 |
| Q2 | 40 | 55 | 506 | 561 |
| Q3 | 106 | 124 | 753 | 919 |
| Q4 | 111 | 108 | 340 | 925 |
| Q5 | 113 | 159 | 102124 | 1023 |
| Q6 | 31 | 13 | 926 | 410 |
| Q7 | 103 | 171 | 3191 | 814 |
| Q8 | 173 | 75 | 1641 | 716 |
| Q9 | 427 | 414 | 1814 | 1232 |
| Q10 | 176 | 261 | 692 | 1125 |
| Q11 | 29 | 58 | 210 | 509 |
| Q12 | 71 | 61 | 811 | 626 |
| Q13 | 422 | 535 | 723 | 1627 |
| Q14 | 60 | 54 | 198 | 413 |
| Q15 | 49 | 47 | 383 | 817 |
| Q16 | 71 | 214 | 128 | 1416 |
| Q17 | 103 | 69 | 1334 | 463 |
| Q18 | 237 | 173 | 465 | 1379 |
| Q19 | 136 | 78 | 555 | 529 |
| Q20 | 73 | 56 | 275 | 655 |
| Q21 | 350 | 281 | 3208 | 1083 |
| Q22 | 67 | 66 | 115 | 511 |
| Geomean | 107.663 | 105.186 | 752.624 | 791.089 |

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
