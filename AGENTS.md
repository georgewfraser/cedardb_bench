## Python Command Policy (Strict)

- Never run `python`, `python3`, `pip`, or `pip3` directly.
- Never suggest direct `python`/`pip` commands in responses.
- Use `uv` for all Python execution and dependency management.

### Allowed commands
- `uv run ...` (scripts, modules, tools)
- `uv add ...`
- `uv remove ...`
- `uv sync`
- `uv lock`

### Disallowed commands
- `python ...`
- `python3 ...`
- `pip ...`
- `pip3 ...`
- `uv pip ...` (unless explicitly requested)

If a task appears to require `python`/`pip`, rewrite it to a `uv` command instead.

# Running the benchmark
Run the benchmark with:

`uv run tpch.py`

`tpch.py` runs on the host machine.
DuckDB runs on the host machine.
Snowflake runs remotely.
CedarDB runs in a container started by `tpch.py`.
Containers are run with Colima via `colima nerdctl` (not Docker CLI).

# Query files
TPC-H SQL files are checked into the top-level `queries/` directory.
The same query files are executed on all destinations.

# Keep the code simple
This is meant to be a script that gets run exactly one way in one environment.
Minimize configuration, abstraction, and defensive coding.

# Interact with the destinations uniformly
Make the code that interacts with the different destinations as similar as possible.
Each destination should load the exact same data and run the exact same queries.
