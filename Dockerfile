FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

RUN useradd --create-home --uid 10001 rosex

WORKDIR /app

COPY pyproject.toml README.md alembic.ini ./
COPY migrations ./migrations
COPY src ./src

RUN pip install --upgrade pip \
    && pip install .

RUN mkdir -p /data \
    && chown -R rosex:rosex /app /data

USER rosex

CMD ["sh", "-c", "alembic upgrade head && rose-x"]
