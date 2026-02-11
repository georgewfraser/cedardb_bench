# TPC-H SF10.0 Benchmark Report (DuckDB vs CedarDB vs ClickHouse vs Database X)

## What Was Done
1. Generated TPC-H data in host DuckDB at SF=10.0.
2. Wrote Parquet files to `tpch_artifacts/data_parquet` in the current working directory.
3. Loaded host DuckDB, containerized CedarDB, and containerized ClickHouse from the same Parquet files.
4. Loaded Database X from the same Parquet files via `PUT` + `COPY INTO` using connection `fivetran`.
5. Ran Q1..Q22 once per engine using the same SQL files in `queries/`.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | ClickHouse (ms) | Database X (ms) |
|---:|---:|---:|---:|---:|
| Q1 | 260 | 176 | 569 | 1701 |
| Q2 | 38 | 78 | 358 | 1906 |
| Q3 | 108 | 214 | 586 | 1319 |
| Q4 | 107 | 129 | 292 | 1002 |
| Q5 | 108 | 146 | 94552 | 1230 |
| Q6 | 32 | 14 | 237 | 300 |
| Q7 | 101 | 171 | 3028 | 1096 |
| Q8 | 142 | 82 | 1110 | 720 |
| Q9 | 405 | 442 | 1614 | 1539 |
| Q10 | 195 | 145 | 459 | 1382 |
| Q11 | 22 | 56 | 165 | 661 |
| Q12 | 85 | 96 | 427 | 519 |
| Q13 | 349 | 702 | 547 | 1751 |
| Q14 | 74 | 58 | 187 | 491 |
| Q15 | 50 | 47 | 341 | 820 |
| Q16 | 70 | 239 | 132 | 1357 |
| Q17 | 106 | 68 | 1228 | 501 |
| Q18 | 212 | 183 | 348 | 1520 |
| Q19 | 152 | 97 | 429 | 513 |
| Q20 | 74 | 49 | 267 | 624 |
| Q21 | 332 | 292 | 2989 | 1114 |
| Q22 | 53 | 69 | 116 | 510 |
| Geomean | 105.663 | 114.690 | 594.397 | 908.336 |

## Artifacts
- DuckDB timings: `tpch_artifacts/results/duckdb.tsv`
- CedarDB timings: `tpch_artifacts/results/cedardb.tsv`
- ClickHouse timings: `tpch_artifacts/results/clickhouse.tsv`
- Database X timings: `tpch_artifacts/results/database_x.tsv`
- Query files: `queries`
- Parquet data: `tpch_artifacts/data_parquet`
- CedarDB log: `tpch_logs/cedardb.log`
- ClickHouse log: `tpch_logs/clickhouse.log`
- DuckDB log: `tpch_logs/duckdb.log`
