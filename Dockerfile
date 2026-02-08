FROM docker.io/cedardb/cedardb:latest

ARG DUCKDB_VERSION=latest

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates curl gzip; \
    rm -rf /var/lib/apt/lists/*; \
    arch="$(dpkg --print-architecture)"; \
    case "${arch}" in \
      amd64) duck_arch='linux-amd64' ;; \
      arm64) duck_arch='linux-arm64' ;; \
      *) echo "Unsupported architecture: ${arch}" >&2; exit 1 ;; \
    esac; \
    if [ "${DUCKDB_VERSION}" = "latest" ]; then \
      DUCKDB_VERSION="$(curl -fsSL https://duckdb.org/data/latest_stable_version.txt)"; \
    fi; \
    curl -fsSL "https://install.duckdb.org/v${DUCKDB_VERSION}/duckdb_cli-${duck_arch}.gz" -o /tmp/duckdb.gz; \
    gunzip -c /tmp/duckdb.gz > /usr/local/bin/duckdb; \
    chmod +x /usr/local/bin/duckdb; \
    rm -f /tmp/duckdb.gz; \
    duckdb -version

COPY verify-hello.sh /usr/local/bin/verify-hello.sh
RUN chmod +x /usr/local/bin/verify-hello.sh
