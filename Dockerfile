FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Installs the locked dependencies, then builds the database from the raw files.
# Only the results of this stage go into the final image.
FROM base AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.19 /uv /bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY data/ data/
RUN test -f data/raw/izsu-yillik-ilce-mahalle-su-tuketimi.csv \
    || { echo "data/raw/ is missing its CSV files, see data/README.md" >&2; exit 1; }
RUN .venv/bin/python -m data.build_db

FROM base
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=build /app/.venv .venv
COPY --from=build /app/data/su.duckdb /srv/data/su.duckdb
COPY agent/ agent/
COPY api/ api/
COPY safety/ safety/
COPY tools/ tools/
COPY data/build_db.py data/raw_files.py data/
COPY config.py llm.py prompts.py run_log.py ./
# The only places the app writes to. compose mounts a volume and a tmpfs here.
RUN mkdir /state /srv/data/su.duckdb.tmp && chown app:app /state /srv/data/su.duckdb.tmp
ENV PATH=/app/.venv/bin:$PATH SU_DB_PATH=/srv/data/su.duckdb STATE_DIR=/state
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
# No access log: it would write every visitor's address to the container output.
CMD ["uvicorn", "api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
