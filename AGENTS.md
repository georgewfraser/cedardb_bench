# Use uv
Use `uv` to manage Python dependencies and perform any python commands.

# Running the benchmark
Run the benchmark with:

`uv run tpch.py`

`tpch.py` runs on the host machine.
DuckDB runs on the host machine.
Snowflake runs remotely.
CedarDB runs in a container started by `tpch.py`.

# Query files
TPC-H SQL files are checked into the top-level `queries/` directory.
The same query files are executed on all destinations.

# Keep the code simple
This is meant to be a script that gets run exactly one way in one environment.
Minimize configuration, abstraction, and defensive coding.

# Interact with the destinations uniformly
Make the code that interacts with the different destinations as similar as possible.
Each destination should load the exact same data and run the exact same queries.
