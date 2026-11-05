FROM python:3.10-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY alembic.ini ./
COPY migrations ./migrations
COPY src/learnguard ./src/learnguard
RUN pip install --no-cache-dir .
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY scripts ./scripts
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "learnguard.cli", "serve"]
