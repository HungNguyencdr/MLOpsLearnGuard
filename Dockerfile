FROM python:3.10-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY learnguard ./learnguard
COPY dashboard ./dashboard
RUN pip install --no-cache-dir .
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY scripts ./scripts
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "learnguard.cli", "serve"]
