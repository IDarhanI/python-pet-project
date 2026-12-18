#!/bin/sh
set -e

# Зависимости уже установлены при сборке в /app/.venv —
# вызываем бинарники напрямую, без uv run (он бы досинхронизировал
# dev-зависимости при каждом старте).
# exec: uvicorn заменяет shell и становится PID 1 — корректно получает SIGTERM.
.venv/bin/alembic upgrade head
exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
