FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -U pip setuptools wheel

COPY . /app

RUN pip install --no-cache-dir -e /app/packages/wa_core \
    -e /app/packages/wa_runtime[api,worker] \
    -e /app/packages/wa_cli
