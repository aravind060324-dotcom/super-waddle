# Mutual Fund FAQ Assistant

Facts-only RAG FAQ for selected **HDFC** Direct Growth mutual fund schemes.

> **Disclaimer (reuse this exact string):**  
> **Facts-only. No investment advice.**

Same constant is set in `.env` / `.env.example` (`DISCLAIMER`), backend `DISCLAIMER_DEFAULT`, and the UI banner.

---

## What this is

A compliance-first assistant that answers **objective scheme facts** (expense ratio, exit load, SIP minimums, riskometer, benchmark, statements process, etc.) from a curated official corpus. It **refuses** investment advice, does **not** compute returns, and returns **at most one citation** plus a last-updated footer.

**Not in scope:** other AMCs, live portfolio/KYC, multi-thread chat persistence, peer “better/worse” rankings.

Pipeline (see [`docs/architecture.md`](docs/architecture.md)):  
`PII → Intent → (Refuse | Performance factsheet | Hybrid RAG) → Format` → single-session UI via `POST /ask`.

---

## Schemes (AMC: HDFC)

Corpus facts as of **2026-11-27** (registry `collected_at`: 2026-11-29). Groww URLs are **seed / discovery**; citations prefer AMC / AMFI / SEBI when present.

| Scheme | `scheme_id` | Seed (Groww) | AMC page |
|--------|-------------|--------------|----------|
| HDFC Large Cap Fund – Direct Growth | `hdfc_large_cap_direct_growth` | [Groww](https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth) | [HDFC](https://www.hdfcfund.com/explore/mutual-funds/hdfc-large-cap-fund/direct) |
| HDFC Mid Cap Fund – Direct Growth | `hdfc_mid_cap_direct_growth` | [Groww](https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth) | [HDFC](https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct) |
| HDFC Small Cap Fund – Direct Growth | `hdfc_small_cap_direct_growth` | [Groww](https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth) | [HDFC](https://www.hdfcfund.com/explore/mutual-funds/hdfc-small-cap-fund/direct) |
| HDFC Multi Cap Fund – Direct Growth | `hdfc_multi_cap_direct_growth` | [Groww](https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth) | [HDFC](https://www.hdfcfund.com/explore/mutual-funds/hdfc-multi-cap-fund/direct) |
| HDFC Silver ETF FoF – Direct Growth | `hdfc_silver_etf_fof_direct_growth` | [Groww](https://groww.in/mutual-funds/hdfc-silver-etf-fof-direct-growth) | [HDFC](https://www.hdfcfund.com/explore/mutual-funds/hdfc-silver-etf-fund-fof/direct) |

Full registry: [`data/registry/sources.json`](data/registry/sources.json).

---

## Prerequisites

| Tool | Notes |
|------|--------|
| Python **3.11+** | Backend + ingest |
| Node.js **18+** + npm | Frontend (Vite) |
| Git | Clone / sync |

API keys are **optional** for local demo:

- No `LLM_API_KEY` → extractive offline answers from retrieved chunks  
- No `EMBEDDING_API_KEY` → local hashing/TF-IDF dense vectors (re-ingest after setting a production embedder)

---

## Setup (cold start)

### Windows (PowerShell)

```powershell
# From project root
Copy-Item .\.env.example .\.env   # if .env missing; add keys when ready

# Create venv + install + start API; -Frontend also opens Vite UI
.\scripts\dev.ps1 -Frontend
```

- API: http://127.0.0.1:8000/health  
- OpenAPI: http://127.0.0.1:8000/docs  
- UI: http://127.0.0.1:5173  

### macOS / Linux (bash)

```bash
cp .env.example .env   # if needed
chmod +x scripts/dev.sh scripts/test.sh
./scripts/dev.sh                # API only
# In another terminal, for UI:
cd frontend && npm install && npm run dev
# Or: ./scripts/dev.sh --frontend
```

### Ingest (rebuild index)

A committed index usually lives under `data/index/active/`. Rebuild after corpus edits:

```powershell
.\.venv\Scripts\Activate.ps1   # Windows; bash: source .venv/bin/activate
$env:PYTHONPATH = "$PWD\backend"   # bash: export PYTHONPATH="$PWD/backend"
python scripts\ingest.py
```

```bash
source .venv/bin/activate
export PYTHONPATH="$PWD/backend"
python scripts/ingest.py
```

Staging validates, then **atomic swap** to `data/index/active`. Failed embeds keep the previous active index.

### Tests

```powershell
.\scripts\test.ps1
```

```bash
./scripts/test.sh
```

Runs pytest (Phases 0–3 + 6 gates) and ruff.

---

## Architecture (overview)

```text
Browser (single-session UI)
    → POST /ask
        → PII guard → Intent classifier
            → ADVISORY / OUT_OF_SCOPE → refusal + one educational link
            → PERFORMANCE → factsheet link only
            → FACTUAL → detect scheme/topic → dense + BM25 → RRF
                        → parent expand → generate → cite (1 URL) → format
```

| Layer | Location |
|-------|----------|
| Guards | `backend/app/guards/` |
| RAG | `backend/app/rag/` |
| Ingest / chunking | `backend/app/ingest/` |
| Eval metrics | `backend/app/eval/` |
| UI | `frontend/` |
| Corpus + index | `data/corpus/`, `data/index/active/` |

Deep dive: [`docs/architecture.md`](docs/architecture.md) · retrieval: [`docs/retrievalstrategy.md`](docs/retrievalstrategy.md) · chunking: [`docs/chunkingstrategy.md`](docs/chunkingstrategy.md).

---

## Ops

- **Re-ingest / freshness / add scheme or topic:** [`docs/runbook.md`](docs/runbook.md)  
- **Deploy (staging / production):** [`docs/deploymentplan.md`](docs/deploymentplan.md)  
- **15-minute demo checklist:** [`docs/demo-script.md`](docs/demo-script.md)  
- Optional: `python scripts/fine_tune_corpus.py` expands cleaned fact templates before ingest  

### Recommended cloud deploy — Railway + Vercel

Step-by-step: [`docs/deploy-railway-vercel.md`](docs/deploy-railway-vercel.md)

| Piece | Platform | Config |
|-------|----------|--------|
| API | **Railway** | `Dockerfile` + `railway.toml` (repo root) |
| UI | **Vercel** | Root directory `frontend/` + `VITE_API_BASE`=Railway URL |

Railway needs `CORS_ORIGINS` (and optional `CORS_ORIGIN_REGEX=https://.*\.vercel\.app`).  
Vercel needs `VITE_API_BASE=https://your-api.up.railway.app` (no trailing slash).

### Self-hosted start (summary)

```powershell
# 1) .env: APP_ENV=production, LLM_API_KEY, EMBEDDING_API_KEY, CORS_ORIGINS=<UI origin>
# 2) Re-ingest so dense vectors match the production embedder
python scripts\ingest.py
# 3) Build UI (same-origin: leave VITE_API_BASE empty; split: pass -ApiBase)
.\scripts\build.ps1
# 4) Start API (Option B same-origin: -ServeFrontend)
.\scripts\start.ps1 -ServeFrontend
# 5) Smoke
.\scripts\smoke.ps1
```

Nginx / systemd samples: [`deploy/nginx.example.conf`](deploy/nginx.example.conf), [`deploy/mf-faq.service.example`](deploy/mf-faq.service.example).  
OpenAPI `/docs` is disabled when `APP_ENV=production`.

---

## Known limitations & non-goals

Summary (full list: [`docs/known-limitations.md`](docs/known-limitations.md)):

- **Five HDFC Direct Growth schemes only** — other AMCs/schemes → out of scope  
- **No investment advice**, no return/CAGR calculations, no peer rankings  
- **Single-session UI** — page reload clears chat; no server-side thread store (Phase 4 skipped)  
- Answers depend on corpus **`last_updated` / facts_as_of`** — stale disclosures need re-ingest  
- Offline / hashing embeddings are for local demo; production should use a configured embedder  
- At most **≤3 sentences** and **exactly one citation** by product design  

---

## Layout

```text
backend/     FastAPI app, guards, RAG, ingest, eval
frontend/    Single-session chat UI (Vite + React)
data/        registry, corpus (raw/cleaned), hybrid index
scripts/     dev, test, ingest, build, start, smoke
deploy/      nginx + systemd examples
docs/        architecture, plan, deployment, strategies, runbook, demo
```

---

## Docs map

| Doc | Role |
|-----|------|
| [Problem statement](docs/problemstatement.md) | Why / what / constraints |
| [Architecture](docs/architecture.md) | End-to-end flow |
| [Phase-wise plan](docs/phasewiseimplementationplan.md) | Build order & status |
| [Runbook](docs/runbook.md) | Re-ingest & extend corpus |
| [Deployment plan](docs/deploymentplan.md) | Environments, ship checklist, start/rollback |
| [Railway + Vercel](docs/deploy-railway-vercel.md) | Split-origin cloud deploy |
| [Demo script](docs/demo-script.md) | &lt;15 min success demo |
| [Known limitations](docs/known-limitations.md) | Ship limitations |
| [Edge cases](docs/edgecases.md) | Corner cases & resolutions |
| [Chunking](docs/chunkingstrategy.md) / [Embedding](docs/embeddingstrategy.md) / [Retrieval](docs/retrievalstrategy.md) | Index & query design |
