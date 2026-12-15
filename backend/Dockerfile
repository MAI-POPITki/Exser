FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

ARG SEMANTIC=false
COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    if [ "$SEMANTIC" = "true" ]; then pip install --no-cache-dir ".[semantic]"; else pip install --no-cache-dir .; fi

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
