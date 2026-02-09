# TPC-H SF0.1 Benchmark Report (DuckDB vs CedarDB)

## What Was Done
1. Generated TPCH SF=0.1 in DuckDB.
2. Exported shared Parquet data under /tmp inside the container.
3. Loaded DuckDB and CedarDB from that same Parquet set.
4. Ran Q1..Q22 with one persistent DuckDB connection and one persistent CedarDB connection.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | CedarDB / DuckDB |
|---:|---:|---:|---:|
| Q1 | 7 | 25 | 3.571 |
| Q2 | 6 | 13 | 2.167 |
| Q3 | 6 | 7 | 1.167 |
| Q4 | 5 | 4 | 0.800 |
| Q5 | 5 | 5 | 1.000 |
| Q6 | 1 | 1 | 1.000 |
| Q7 | 8 | 4 | 0.500 |
| Q8 | 6 | 3 | 0.500 |
| Q9 | 10 | 9 | 0.900 |
| Q10 | 10 | 5 | 0.500 |
| Q11 | 7 | 7 | 1.000 |
| Q12 | 4 | 2 | 0.500 |
| Q13 | 17 | 11 | 0.647 |
| Q14 | 3 | 1 | 0.333 |
| Q15 | 3 | 4 | 1.333 |
| Q16 | 7 | 9 | 1.286 |
| Q17 | 4 | 2 | 0.500 |
| Q18 | 8 | 10 | 1.250 |
| Q19 | 4 | 3 | 0.750 |
| Q20 | 5 | 2 | 0.400 |
| Q21 | 14 | 8 | 0.571 |
| Q22 | 4 | 3 | 0.750 |
| Geomean | 5.630 | 4.606 | 0.818 |

## Artifacts
- DuckDB timings: `/tmp/tpch_py_sf0.1/results/duckdb.tsv`
- CedarDB timings: `/tmp/tpch_py_sf0.1/results/cedardb.tsv`
- Query files: `/tmp/tpch_py_sf0.1/queries`
- Parquet data: `/tmp/tpch_py_sf0.1/data_parquet`
