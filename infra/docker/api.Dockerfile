FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md alembic.ini requirements.txt ./
COPY apps/api ./apps/api
COPY data ./data

RUN pip install --upgrade pip \
    && pip install --constraint requirements.txt . \
    && groupadd --system careflow \
    && useradd --system --gid careflow --home /app careflow \
    && mkdir -p /app/var/objects \
    && chown -R careflow:careflow /app

USER careflow
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"

CMD ["sh", "-c", "python -m alembic upgrade head && python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000"]
