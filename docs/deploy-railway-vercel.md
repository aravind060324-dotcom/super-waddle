# Deploy: Railway (API) + Vercel (UI)

Split-origin production setup for the Mutual Fund FAQ Assistant.  
Companion to [`deploymentplan.md`](./deploymentplan.md).

```text
Browser (Vercel)  --POST /ask-->  FastAPI (Railway)  -->  Groq LLM + Embedding API
                     CORS                         data/index/active
```

**Disclaimer:** `Facts-only. No investment advice.`

---

## 1. Prerequisites

| Item | Notes |
|------|--------|
| GitHub repo with this project | Railway + Vercel deploy from Git |
| Groq API key | `LLM_API_KEY` — [console.groq.com](https://console.groq.com) |
| Embedding API key (recommended) | OpenAI `EMBEDDING_API_KEY` for `text-embedding-3-small` |
| Or fallback | `ALLOW_FALLBACK_EMBEDDINGS=true` uses the hashing index baked in the Docker image |

---

## 2. Railway — backend

### 2.1 Create service

1. [Railway](https://railway.app) → **New Project** → **Deploy from GitHub** → select this repo.  
2. **Root Directory must be `/` (repo root)** — do **not** set it to `frontend` or `backend`.  
3. Builder: **Dockerfile** (Settings → Build → Dockerfile). Set `RAILWAY_DOCKERFILE_PATH=Dockerfile` if asked.  
4. Clear any custom Start Command override that still runs `bash scripts/railway_start.sh` —  
   `railway.toml` / Dockerfile already start uvicorn on `0.0.0.0:$PORT`.  
5. Generate a public domain: **Settings → Networking → Generate Domain**  
   Example: `https://mf-faq-production.up.railway.app`  
6. After the domain changes, update Vercel `VITE_API_BASE` to that HTTPS URL and **redeploy** Vercel.

### 2.1b Fix: “Application failed to respond” / 502

| Check | Action |
|------|--------|
| Builder | Must be **Dockerfile**, not a broken Railpack/custom bash start |
| Root Directory | Blank / `/` only |
| Deploy logs | Must show `Uvicorn running on http://0.0.0.0:$PORT` |
| `/health` | Must return HTTP 200 JSON (status may be `degraded`) |
| Vercel `VITE_API_BASE` | Exact current Railway HTTPS origin (no trailing slash) |

### 2.2 Environment variables

Set in Railway → **Variables** (not in git):

| Variable | Example / value |
|----------|-----------------|
| `APP_ENV` | `production` |
| `SERVE_FRONTEND` | `false` |
| `DISCLAIMER` | `Facts-only. No investment advice.` |
| `LLM_API_KEY` | *(Groq key)* |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | `openai/gpt-oss-20b` (or a model your key can access) |
| `CORS_ORIGINS` | `https://YOUR-APP.vercel.app` (production UI origin, no trailing slash) |
| `CORS_ORIGIN_REGEX` | `https://.*\.vercel\.app` (optional; covers preview deploys) |
| `EMBEDDING_API_KEY` | *(OpenAI key — recommended)* |
| `EMBEDDING_BASE_URL` | `https://api.openai.com/v1` |
| `EMBEDDING_MODEL` | `text-embedding-3-small` |
| `RAILWAY_REINGEST` | `true` once (or every deploy) after setting embedding key |
| `ALLOW_FALLBACK_EMBEDDINGS` | `true` only if you skip OpenAI embeddings |
| `ALLOW_OFFLINE_LLM` | `false` (keep false when Groq key is set) |
| `RAILPACK_PYTHON_VERSION` | `3.11` (optional; also set via `.python-version`) |

`PORT` is injected by Railway — do not override.

Optional if Dockerfile builder is selected in the dashboard:

| Variable | Value |
|----------|--------|
| `RAILWAY_DOCKERFILE_PATH` | `Dockerfile` |

### 2.3 Index / embeddings

- Docker **build** runs `scripts/ingest.py` and bakes a **hashing_local** index (no API key needed at build).  
- For production-quality dense vectors: set `EMBEDDING_API_KEY` and `RAILWAY_REINGEST=true`, redeploy, then you can set `RAILWAY_REINGEST=false` and `ALLOW_FALLBACK_EMBEDDINGS=false`.  
- Without OpenAI: set `ALLOW_FALLBACK_EMBEDDINGS=true` so startup accepts the baked index.

### 2.4 Verify API

```bash
curl -s https://YOUR-RAILWAY-DOMAIN/health
curl -s -X POST https://YOUR-RAILWAY-DOMAIN/ask \
  -H "Content-Type: application/json" \
  -d '{"text":"What is the expense ratio of HDFC Large Cap Fund Direct Growth?"}'
```

Expect `services.index=ready`. OpenAPI `/docs` is **off** in production.

---

## 3. Vercel — frontend

### 3.1 Create project

1. [Vercel](https://vercel.com) → **Add New** → **Project** → import the same GitHub repo.  
2. **Root Directory:** `frontend`  
3. Framework preset: **Vite** (see `frontend/vercel.json`).  
4. Build: `npm run build` · Output: `dist`

### 3.2 Environment variables

| Variable | Value |
|----------|--------|
| `VITE_API_BASE` | `https://YOUR-RAILWAY-DOMAIN` (**no** trailing slash) |

Set for **Production** (and Preview if you want preview UIs to hit the same API).

Redeploy after changing `VITE_API_BASE` (it is baked in at build time).

### 3.3 Verify UI

Open the Vercel URL → disclaimer visible → ask an example question → cited answer or correct refusal.

If the browser shows a CORS error, add the exact Vercel origin to Railway `CORS_ORIGINS` (and/or enable `CORS_ORIGIN_REGEX`).

---

## 4. Wire-up checklist

- [ ] Railway health `200` with `index=ready`  
- [ ] Railway `CORS_ORIGINS` includes production Vercel URL  
- [ ] Vercel `VITE_API_BASE` = Railway HTTPS origin  
- [ ] Factual + advisory + performance smokes (or `./scripts/smoke.sh https://YOUR-RAILWAY-DOMAIN`)  
- [ ] No secrets in git; only platform env vars  

---

## 5. Updates after go-live

| Change | Where |
|--------|--------|
| Corpus / facts | Edit `data/corpus`, push; set `RAILWAY_REINGEST=true` for one Railway deploy |
| LLM / embedding keys | Railway variables → redeploy (reingest if embeddings change) |
| UI copy / React | Push → Vercel rebuild (no Railway needed) |
| New Vercel production domain | Update Railway `CORS_ORIGINS` |

---

## 6. Local smoke against deployed API

```powershell
.\scripts\smoke.ps1 -BaseUrl https://YOUR-RAILWAY-DOMAIN
```

```bash
./scripts/smoke.sh https://YOUR-RAILWAY-DOMAIN
```
