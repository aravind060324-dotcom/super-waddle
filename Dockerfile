# Railway backend image — keep this path boring and reliable.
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
    CORS_ORIGINS=https://super-waddle-roan.vercel.app \
    CORS_ORIGIN_REGEX="https://.*\\.vercel\\.app" \
    DISCLAIMER="Facts-only. No investment advice."

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY data /app/data
COPY scripts /app/scripts

# Fail the image build if bootstrap index is missing (do not rely on runtime ingest).
# If this fails with missing files, check .dockerignore still allows data/index/active/**
RUN ls -la /app/data/index/active/ \
    && test -f /app/data/index/active/children.json \
    && test -f /app/data/index/active/meta.json \
    && echo "Index OK" \
    && python -c "from app.main import app; print('import OK', app.title)"

EXPOSE 8000

# Railway injects PORT. Bind 0.0.0.0. No bash start script.
CMD ["sh", "-c", "export PYTHONPATH=/app/backend; exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --app-dir backend"]
