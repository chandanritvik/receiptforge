FROM python:3.12-slim AS runtime

ARG INSTALL_AI=0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        gosu \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY api/pyproject.toml ./
COPY api/app ./app

RUN python -m pip install --upgrade pip \
    && if [ "$INSTALL_AI" = "1" ]; then \
        python -m pip install --no-cache-dir '.[paddle,docling]'; \
    else \
        python -m pip install --no-cache-dir .; \
    fi

COPY docker/entrypoint.sh /usr/local/bin/receiptforge-entrypoint
RUN chmod +x /usr/local/bin/receiptforge-entrypoint \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /data/uploads \
    && chown -R appuser:appuser /data /app

ENV UPLOAD_DIR=/data/uploads

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

ENTRYPOINT ["/usr/local/bin/receiptforge-entrypoint"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
