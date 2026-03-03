# ─────────────────────────────────────────────
# Dremio Monitor — Dockerfile
# ─────────────────────────────────────────────
FROM python:3.11-slim

# Prevent .pyc files and enable stdout flushing
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Upgrade pip FIRST, then install dependencies (order matters)
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY . /app/

# Health check — verifies container is alive
HEALTHCHECK --interval=60s --timeout=10s --retries=3 \
    CMD python -c "import schedule; print('OK')" || exit 1

CMD ["python", "main.py"]