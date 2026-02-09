# TPC-H SF10 Benchmark Report (DuckDB vs CedarDB)

## What Was Done
1. Generated TPCH SF=10 in DuckDB.
2. Exported shared Parquet data under /tmp inside the container.
3. Loaded DuckDB and CedarDB from that same Parquet set.
4. Ran Q1..Q22 with one persistent DuckDB connection and one persistent CedarDB connection.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | CedarDB / DuckDB |
|---:|---:|---:|---:|
| Q1 | 230 | 228 | 0.991 |
| Q2 | 40 | 56 | 1.400 |
| Q3 | 104 | 184 | 1.769 |
| Q4 | 108 | 132 | 1.222 |
| Q5 | 107 | 152 | 1.421 |
| Q6 | 25 | 14 | 0.560 |
| Q7 | 111 | 137 | 1.234 |
| Q8 | 143 | 79 | 0.552 |
| Q9 | 584 | 468 | 0.801 |
| Q10 | 201 | 195 | 0.970 |
| Q11 | 30 | 53 | 1.767 |
| Q12 | 74 | 67 | 0.905 |
| Q13 | 465 | 767 | 1.649 |
| Q14 | 68 | 37 | 0.544 |
| Q15 | 50 | 49 | 0.980 |
| Q16 | 90 | 207 | 2.300 |
| Q17 | 104 | 93 | 0.894 |
| Q18 | 257 | 198 | 0.770 |
| Q19 | 147 | 139 | 0.946 |
| Q20 | 70 | 48 | 0.686 |
| Q21 | 402 | 305 | 0.759 |
| Q22 | 72 | 71 | 0.986 |
| Geomean | 112.346 | 113.960 | 1.014 |

## Artifacts
- DuckDB timings: `/tmp/tpch_py_sf10/results/duckdb.tsv`
- CedarDB timings: `/tmp/tpch_py_sf10/results/cedardb.tsv`
- Query files: `/tmp/tpch_py_sf10/queries`
- Parquet data: `/tmp/tpch_py_sf10/data_parquet`
