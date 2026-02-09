FROM docker.io/cedardb/cedardb:latest

RUN apt-get update && apt-get install -y --no-install-recommends curl gzip python3 python3-pip && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL https://install.duckdb.org | bash && ln -sf /root/.duckdb/cli/latest/duckdb /usr/local/bin/duckdb
RUN python3 -m pip install --no-cache-dir --break-system-packages duckdb "psycopg[binary]" pytz

COPY tpch.py /usr/local/bin/tpch.py
RUN chmod +x /usr/local/bin/tpch.py
