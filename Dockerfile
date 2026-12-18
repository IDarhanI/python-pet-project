# Базовый образ — Python 3.12 slim (в 5–10 раз меньше полного)
FROM python:3.12-slim

# uv из официального образа astral-sh/uv (multi-stage: берём бинарник, ничего не устанавливая)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Сначала — только файлы зависимостей (для кэширования слоёв)
COPY pyproject.toml uv.lock ./

# Устанавливаем зависимости: строго по uv.lock, без dev-зависимостей
RUN uv sync --frozen --no-dev

# И только теперь — код (меняется часто, кэш слоёв зависимостей не сбрасывается)
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini ./

# entrypoint: миграции, потом uvicorn (exec — чтобы uvicorn стал PID 1 и получал SIGTERM)
COPY entrypoint.sh ./
RUN chmod +x entrypoint.sh

ENTRYPOINT ["./entrypoint.sh"]