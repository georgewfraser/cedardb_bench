#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p tpch_logs

colima nerdctl -- build -t cedardb-duckdb:local -f Dockerfile .
colima nerdctl -- run --rm --entrypoint /usr/bin/env \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$PWD:/out/report" \
  -v "$PWD/tpch_logs:/out/logs" \
  cedardb-duckdb:local \
  python3 /usr/local/bin/tpch.py | tee "$PWD/tpch_logs/run_sf0.1.log"
