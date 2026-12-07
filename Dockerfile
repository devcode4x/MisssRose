FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=10000

RUN groupadd --system rosex \
    && useradd --system --gid rosex --home-dir /app rosex

WORKDIR /app

COPY pyproject.toml README.md alembic.ini ./
COPY migrations ./migrations
COPY src ./src
COPY scripts ./scripts

RUN python -m pip install --upgrade pip setuptools wheel \
    && python -m pip install .

RUN chmod +x /app/scripts/render-start.sh \
    && mkdir -p /data \
    && chown -R rosex:rosex /app /data

USER rosex

EXPOSE 10000

CMD ["bash", "/app/scripts/render-start.sh"]
