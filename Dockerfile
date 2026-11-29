# Backend image for Railway (frontend deploys separately on Vercel).
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    APP_ENV=production \
    SERVE_FRONTEND=false \
    ALLOW_FALLBACK_EMBEDDINGS=true \
    ALLOW_OFFLINE_LLM=true \
    EMBEDDING_BACKEND=hashing_local \
    CORS_ORIGIN_REGEX="https://.*\\.vercel\\.app" \
    DISCLAIMER="Facts-only. No investment advice."

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY data/corpus /app/data/corpus
COPY data/registry /app/data/registry
COPY data/index /app/data/index
COPY scripts/ingest.py /app/scripts/ingest.py
COPY scripts/railway_start.py /app/scripts/railway_start.py
COPY scripts/railway_start.sh /app/scripts/railway_start.sh

RUN (test -f /app/data/index/active/children.json \
        || EMBEDDING_BACKEND=hashing_local PYTHONPATH=/app/backend python /app/scripts/ingest.py)

EXPOSE 8000

CMD ["python", "/app/scripts/railway_start.py"]
