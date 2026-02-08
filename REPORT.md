# TPC-H SF10 Benchmark Report (DuckDB vs CedarDB)

## Objective
Run an apples-to-apples TPC-H benchmark at **SF=10 (~10GB class dataset)** using a shared data pipeline:
- Generate TPCH data once.
- Export once to disk in **Parquet**.
- Load both databases from the same Parquet files.
- Run TPC-H Q1..Q22 on both.
- Report per-query runtime and geomean.

## Environment
- Host: macOS (Apple Silicon)
- Container runtime: Colima + containerd
- Colima VM config for this run: **8 vCPUs**, 12 GB RAM, 50 GB disk
- Benchmark container image: `cedardb-duckdb:local`
- Benchmark driver script: `/Users/george/Documents/cedardb_bench/tpch_duckdb_cedardb_benchmark.sh`

## What Was Done
1. Configured container runtime to 8 CPUs (`colima start --runtime containerd --cpu 8 --memory 12 --disk 50`).
2. Ran benchmark with `SCALE_FACTOR=10` in container.
3. Script behavior:
   - Uses all visible CPUs for DuckDB (`PRAGMA threads=<cpu_count>`), including generation, export, import, and query execution.
   - Uses CedarDB default internal parallel execution.
   - Generates TPCH data using DuckDB `tpch` extension (`CALL dbgen(sf=10)`).
   - Derives canonical schema from DuckDB catalog to avoid Parquet type mismatch.
   - Exports tables to Parquet: `region, nation, part, supplier, partsupp, customer, orders, lineitem`.
   - Loads DuckDB and CedarDB from the same Parquet files.
   - Extracts official TPCH query text (Q1..Q22) from DuckDB tpch extension.
   - Executes each query and records wall-clock runtime in ms.
   - Computes geometric mean over all 22 query runtimes.

## Results
| Query | DuckDB (ms) | CedarDB (ms) | CedarDB / DuckDB |
|---:|---:|---:|---:|
| Q1 | 3526 | 663 | 0.188 |
| Q2 | 446 | 217 | 0.487 |
| Q3 | 3792 | 380 | 0.100 |
| Q4 | 2670 | 285 | 0.107 |
| Q5 | 4403 | 261 | 0.059 |
| Q6 | 3351 | 75 | 0.022 |
| Q7 | 4565 | 190 | 0.042 |
| Q8 | 5038 | 307 | 0.061 |
| Q9 | 6063 | 486 | 0.080 |
| Q10 | 4482 | 263 | 0.059 |
| Q11 | 478 | 88 | 0.184 |
| Q12 | 3626 | 208 | 0.057 |
| Q13 | 2055 | 747 | 0.364 |
| Q14 | 4022 | 174 | 0.043 |
| Q15 | 3595 | 115 | 0.032 |
| Q16 | 385 | 260 | 0.675 |
| Q17 | 3731 | 123 | 0.033 |
| Q18 | 2658 | 329 | 0.124 |
| Q19 | 5090 | 262 | 0.051 |
| Q20 | 4263 | 117 | 0.027 |
| Q21 | 4213 | 377 | 0.089 |
| Q22 | 692 | 103 | 0.149 |
| Geomean | 2636.210 | 228.408 | 0.087 |

## Artifacts
- Data files: `/Users/george/Documents/cedardb_bench/tpch_sf10/data_parquet`
- Query files: `/Users/george/Documents/cedardb_bench/tpch_sf10/queries`
- Raw timings:
  - `/Users/george/Documents/cedardb_bench/tpch_sf10/results/duckdb.tsv`
  - `/Users/george/Documents/cedardb_bench/tpch_sf10/results/cedardb.tsv`
- Summary table source: `/Users/george/Documents/cedardb_bench/tpch_sf10/results/summary.md`

## Notes
- This report captures one benchmark run under the above environment/configuration.
- For strict reproducibility across runs, keep runtime CPU/memory settings, image version, and script unchanged.
