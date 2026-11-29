# Deploy: Render (API) + Vercel (UI)

## Fix for `No such file or directory: 'backend/requirements.txt'`

That means the build ran **inside** `backend/` (or another subfolder), so `backend/requirements.txt` is the wrong relative path.

**In Render → Service → Settings:**

| Setting | Correct value |
|---------|----------------|
| **Root Directory** | leave **empty** (repo root) |
| **Build Command** | `pip install -r requirements.txt && PYTHONPATH=backend python scripts/ingest.py` |
| **Start Command** | `bash scripts/render_start.sh` |
| **Health Check Path** | `/health` |

Use the **root** `requirements.txt` (not `backend/requirements.txt`) when Root Directory is empty.

If you intentionally set Root Directory to `backend`, then use:

- Build: `pip install -r requirements.txt && cd .. && PYTHONPATH=backend python scripts/ingest.py`
- Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`

Preferred: Root Directory empty + commands above (or `render.yaml` Blueprint).

---

## Quick setup

1. Push latest code (includes `render.yaml`, `scripts/render_start.sh`).
2. Render → **New** → **Web Service** (or Blueprint from `render.yaml`).
3. Root Directory: **empty**.
4. Build / Start as in the table above.
5. Env vars: `APP_ENV=production`, `LLM_API_KEY`, `CORS_ORIGINS=https://YOUR-APP.vercel.app`, and either `EMBEDDING_API_KEY` or `ALLOW_FALLBACK_EMBEDDINGS=true`.
6. Vercel: `VITE_API_BASE=https://YOUR-SERVICE.onrender.com` (no trailing slash).
