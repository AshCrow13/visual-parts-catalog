FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir uv \
    && adduser --disabled-password --gecos "" appuser

COPY pyproject.toml uv.lock* .python-version ./
RUN uv sync --frozen --no-dev

COPY app ./app
COPY sample_data ./sample_data

RUN mkdir -p /app/data && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
