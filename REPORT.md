# TPC-H SF10.0 Benchmark Report (DuckDB vs CedarDB vs Snowflake)

## What Was Done
1. Generated TPC-H data in host DuckDB at SF=10.0.
2. Wrote Parquet files to `tpch_artifacts/data_parquet` in the current working directory.
3. Loaded host DuckDB and containerized CedarDB from the same Parquet files.
4. Loaded Snowflake from the same Parquet files via `PUT` + `COPY INTO` using connection `fivetran`.
5. Ran Q1..Q22 once per engine.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | Snowflake (ms) | CedarDB / DuckDB | Snowflake / DuckDB |
|---:|---:|---:|---:|---:|---:|
| Q1 | 238 | 198 | 824 | 0.832 | 3.462 |
| Q2 | 35 | 62 | 1003 | 1.771 | 28.657 |
| Q3 | 109 | 177 | 861 | 1.624 | 7.899 |
| Q4 | 102 | 131 | 609 | 1.284 | 5.971 |
| Q5 | 102 | 146 | 1188 | 1.431 | 11.647 |
| Q6 | 36 | 14 | 411 | 0.389 | 11.417 |
| Q7 | 108 | 115 | 913 | 1.065 | 8.454 |
| Q8 | 139 | 99 | 1031 | 0.712 | 7.417 |
| Q9 | 389 | 422 | 1641 | 1.085 | 4.219 |
| Q10 | 164 | 181 | 1331 | 1.104 | 8.116 |
| Q11 | 22 | 71 | 508 | 3.227 | 23.091 |
| Q12 | 80 | 70 | 614 | 0.875 | 7.675 |
| Q13 | 337 | 734 | 1578 | 2.178 | 4.682 |
| Q14 | 74 | 53 | 390 | 0.716 | 5.270 |
| Q15 | 49 | 46 | 852 | 0.939 | 17.388 |
| Q16 | 70 | 210 | 1265 | 3.000 | 18.071 |
| Q17 | 102 | 71 | 547 | 0.696 | 5.363 |
| Q18 | 206 | 253 | 1960 | 1.228 | 9.515 |
| Q19 | 146 | 94 | 468 | 0.644 | 3.205 |
| Q20 | 72 | 48 | 708 | 0.667 | 9.833 |
| Q21 | 329 | 294 | 1341 | 0.894 | 4.076 |
| Q22 | 52 | 67 | 511 | 1.288 | 9.827 |
| Geomean | 102.843 | 113.128 | 840.570 | 1.100 | 8.173 |

## Artifacts
- DuckDB timings: `tpch_artifacts/results/duckdb.tsv`
- CedarDB timings: `tpch_artifacts/results/cedardb.tsv`
- Snowflake timings: `tpch_artifacts/results/snowflake.tsv`
- Query files: `queries`
- Parquet data: `tpch_artifacts/data_parquet`
- CedarDB log: `tpch_logs/cedardb.log`
- DuckDB log: `tpch_logs/duckdb.log`
