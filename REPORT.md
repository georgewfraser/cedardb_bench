# TPC-H SF0.01 Benchmark Report (DuckDB vs CedarDB vs Snowflake)

## What Was Done
1. Generated TPC-H data in host DuckDB at SF=0.01.
2. Wrote Parquet files to `/Users/george/Documents/cedardb_bench/tpch_artifacts/sf0_01/data_parquet` in the current working directory.
3. Loaded host DuckDB and containerized CedarDB from the same Parquet files.
4. Loaded Snowflake via `snowflake-connector-python` using connection `fivetran`.
5. Ran Q1..Q22 once per engine.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | Snowflake (ms) | CedarDB / DuckDB | Snowflake / DuckDB |
|---:|---:|---:|---:|---:|---:|
| Q1 | 4 | 23 | 267 | 5.750 | 66.750 |
| Q2 | 6 | 25 | 682 | 4.167 | 113.667 |
| Q3 | 3 | 14 | 421 | 4.667 | 140.333 |
| Q4 | 2 | 3 | 225 | 1.500 | 112.500 |
| Q5 | 3 | 4 | 256 | 1.333 | 85.333 |
| Q6 | 0 | 2 | 134 | inf | inf |
| Q7 | 3 | 3 | 386 | 1.000 | 128.667 |
| Q8 | 3 | 2 | 270 | 0.667 | 90.000 |
| Q9 | 3 | 4 | 255 | 1.333 | 85.000 |
| Q10 | 4 | 3 | 334 | 0.750 | 83.500 |
| Q11 | 2 | 5 | 259 | 2.500 | 129.500 |
| Q12 | 2 | 2 | 215 | 1.000 | 107.500 |
| Q13 | 2 | 4 | 202 | 2.000 | 101.000 |
| Q14 | 1 | 1 | 178 | 1.000 | 178.000 |
| Q15 | 1 | 3 | 263 | 3.000 | 263.000 |
| Q16 | 3 | 3 | 218 | 1.000 | 72.667 |
| Q17 | 1 | 1 | 298 | 1.000 | 298.000 |
| Q18 | 3 | 4 | 246 | 1.333 | 82.000 |
| Q19 | 3 | 2 | 251 | 0.667 | 83.667 |
| Q20 | 3 | 2 | 283 | 0.667 | 94.333 |
| Q21 | 5 | 3 | 326 | 0.600 | 65.200 |
| Q22 | 2 | 2 | 263 | 1.000 | 131.500 |
| Geomean | 2.429 | 3.396 | 268.311 | 1.398 | 110.449 |

## Artifacts
- DuckDB timings: `/Users/george/Documents/cedardb_bench/tpch_artifacts/sf0_01/results/duckdb.tsv`
- CedarDB timings: `/Users/george/Documents/cedardb_bench/tpch_artifacts/sf0_01/results/cedardb.tsv`
- Snowflake timings: `/Users/george/Documents/cedardb_bench/tpch_artifacts/sf0_01/results/snowflake.tsv`
- Query files: `/Users/george/Documents/cedardb_bench/queries`
- Parquet data: `/Users/george/Documents/cedardb_bench/tpch_artifacts/sf0_01/data_parquet`
- CedarDB log: `/Users/george/Documents/cedardb_bench/tpch_logs/cedardb_sf0.01.log`
- DuckDB log: `/Users/george/Documents/cedardb_bench/tpch_logs/duckdb_sf0.01.log`
