# Redline (redline) — containerized dev & runtime manifest.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY benchmarks/ ./benchmarks/
COPY evals/ ./evals/
COPY ee/ ./ee/
COPY srv/ ./srv/
COPY db/ ./db/

FROM base AS test
COPY tests/ ./tests/
# web/ + db/ sources are part of the contract surface verified by tests
# (node_modules/.next excluded via .dockerignore)
COPY web/ ./web/
COPY db/ ./db/
# governance docs are part of the contract surface verified by tests
COPY AGENTS.md CLAUDE.md PROJECT_SPEC.md TASKS.md ./
COPY docs/ ./docs/
RUN pip install --no-cache-dir -e ".[dev]"
CMD ["python3", "-m", "pytest", "tests/", "-q"]

# verify reproduces committed reports byte-for-byte
FROM test AS verify
RUN python3 -m benchmarks.run && python3 -m evals.run && \
    python3 -m pytest tests/ -q

FROM base AS runtime
RUN pip install --no-cache-dir -e .
CMD ["python3", "-m", "srv.run_pg", "--init-db"]
