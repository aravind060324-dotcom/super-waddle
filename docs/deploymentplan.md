# Deployment Plan

Mutual Fund FAQ Assistant (Facts-Only Q&A)  
Based on [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md), [`architecture.md`](./architecture.md), and [`runbook.md`](./runbook.md).

**Scope:** Ship Phases **0–3, 5–7** (Phase **4** multi-thread API skipped). Product surface is a single-session UI calling `POST /ask`.

---

## 1. Goals & Non-Goals

| Goal | Detail |
|------|--------|
| Reliable API | FastAPI serves `/health`, `/ask`, `/gate` with active index loaded |
| Usable UI | Static Vite build talks to API; disclaimer + examples on load |
| Production-grade retrieval | Dense embeddings match `data/index/active/meta.json` (no hashing fallback in prod unless explicitly accepted) |
| Compliance retained | PII refuse, advisory refuse, ≤3 sentences, exactly 1 citation, footer |
| Ops clarity | Re-ingest + rollback without wiping last-good index |

| Non-goal | Reason |
|----------|--------|
| Multi-thread / persistent chat | Phase 4 skipped |
| Live scrape at request time | Offline curated corpus + ingest only |
| Multi-region HA / K8s-first | Lightweight single-service deploy is enough for this scope |
| Other AMCs / schemes | Corpus limited to five HDFC Direct Growth schemes |

---

## 2. What Gets Deployed

```mermaid
flowchart TB
    subgraph Client
        UI[Static UI<br/>frontend/dist]
    end
    subgraph Runtime
        API[FastAPI / uvicorn<br/>backend]
        IDX[(data/index/active<br/>dense + BM25 + parents)]
    end
    subgraph External
        LLM[Chat LLM<br/>Groq OpenAI-compatible]
        EMB[Embedding API<br/>e.g. text-embedding-3-small]
    end
    UI -->|POST /ask| API
    API --> IDX
    API --> LLM
    API -->|query embed| EMB
```

| Artifact | Source | Runtime role |
|----------|--------|--------------|
| API process | `backend/` + venv deps | Pipeline: PII → intent → RAG/refuse/performance → format |
| Active index | `data/index/active/` (from `scripts/ingest.py`) | Hybrid retrieval; must match embedding config |
| Corpus (ops only) | `data/corpus/`, `data/registry/` | Rebuild index; not required on every request path if index is shipped |
| Frontend | `frontend/` → `npm run build` → `dist/` | Single-session chat; `VITE_API_BASE` → API origin |
| Secrets | Host env / secret store (never git) | `LLM_*`, `EMBEDDING_*`, `CORS_ORIGINS`, `DISCLAIMER` |

**Disclaimer string (do not drift):** `Facts-only. No investment advice.`

---

## 3. Environments

| Env | Purpose | Typical hosts | Notes |
|-----|---------|---------------|-------|
| **Local** | Dev / demo | `127.0.0.1:8000` + Vite `:5173` | `scripts/dev.ps1` / `dev.sh`; keys optional (extractive + hashing fallback) |
| **Staging** | Pre-prod gates | Staging API + staging UI origin | Production-like keys + re-ingested index; run Phase 6 suite |
| **Production** | User-facing | Public HTTPS API + static UI (or same origin) | Keys required; CORS locked; `APP_ENV=production` |

Promotion rule: **staging green → promote same git SHA + same index build** (or re-ingest in prod with staging-validated corpus).

---

## 4. Prerequisites (production)

| Requirement | Why |
|-------------|-----|
| Python **3.11+** | Backend + ingest |
| Node.js **18+** | Frontend build only (not needed at API runtime if static files are pre-built) |
| `LLM_API_KEY` (+ `LLM_BASE_URL`, `LLM_MODEL`) | Chat generation; empty → extractive offline (acceptable for local/demo, weak for prod UX) |
| `EMBEDDING_API_KEY` (+ model/base URL) **and re-ingest** | Dense vectors must match query embedder (`meta.json`); hashing_local is local-only fallback |
| Populated `data/index/active/` | `/health` reports index; empty/missing → degraded |
| HTTPS + locked `CORS_ORIGINS` | Browser UI → API |
| Disk for index + optional backup copies | Staging swap + `backup-YYYYMMDD` habit ([`runbook.md`](./runbook.md)) |

Copy template: `.env.example` → host secrets. Never commit `.env`.

---

## 5. Deployment Topology (recommended)

### Option A — Split origins (recommended: **Railway + Vercel**)

Full steps: [`deploy-railway-vercel.md`](./deploy-railway-vercel.md)

| Layer | Host | How |
|-------|------|-----|
| API | **Railway** | `Dockerfile` + `railway.toml`; public domain; env vars for LLM/embeddings/CORS |
| UI | **Vercel** | Project root = `frontend/`; `VITE_API_BASE` = Railway HTTPS URL |

Also works with any static host + VM:

1. Build UI: `cd frontend && npm ci && npm run build`
2. Host `frontend/dist` on static hosting / CDN / nginx
3. Run API: uvicorn on private/public port behind reverse proxy
4. Set build-time `VITE_API_BASE=https://api.example.com` (empty = same-origin relative `/ask`)
5. Set API `CORS_ORIGINS` to the exact UI origin(s); optional `CORS_ORIGIN_REGEX` for Vercel previews

### Option B — Same origin (simple single VM)

1. Build UI into `frontend/dist`
2. Serve static files from nginx (or mount behind the same reverse proxy)
3. Proxy `/ask`, `/gate`, `/health`, `/docs` to uvicorn
4. Leave `VITE_API_BASE` empty so the browser calls same-host paths

### Option C — Local / demo only

`.\scripts\dev.ps1 -Frontend` (or `./scripts/dev.sh --frontend`) — not a production topology.

**Not required for v1:** Docker/K8s. Add containers later if the host standard demands them; keep the same env + index contract.

---

## 6. Phase-Aligned Ship Checklist

Maps to milestone **M4 — Ship** (Phases 6–7) in the implementation plan.

### 6.1 Pre-flight (compliance & quality)

From Phase 6 exit criteria:

- [ ] `.\scripts\test.ps1` / `./scripts/test.sh` green (Phases 0–3 + 6 gates)
- [ ] Advisory / performance / PII fixtures pass (no advice leakage; PII not in logs)
- [ ] Retrieval gates: Precision@5, scheme@1, topic@1 within plan thresholds
- [ ] Golden factual answers: ≤3 sentences, **exactly one** citation, last-updated footer
- [ ] Manual UI checklist: welcome, 3 examples, sticky disclaimer, citation links, mobile width

### 6.2 Index & embeddings

- [ ] Corpus `facts_as_of` / registry dates reviewed
- [ ] Production `EMBEDDING_*` set
- [ ] `python scripts/ingest.py` → staging validate → atomic swap → smoke OK
- [ ] `data/index/active/meta.json` embedding model matches runtime settings
- [ ] Optional backup of previous `data/index/active/` → `data/index/backup-YYYYMMDD/`

### 6.3 Config hardening

- [ ] `APP_ENV=production`
- [ ] `API_HOST` / reverse-proxy binding appropriate (not open debug on public if unintended)
- [ ] `CORS_ORIGINS` = production UI origin(s) only
- [ ] `DISCLAIMER=Facts-only. No investment advice.`
- [ ] Secrets injected via host/secret manager; absent from image layers and git
- [ ] `THREADS_DB_PATH` unused for product path (Phase 4 skipped) — ignore or omit

### 6.4 Frontend build

- [ ] `VITE_API_BASE` set for Option A, or empty for Option B
- [ ] `npm run build` succeeds; deploy `dist/`
- [ ] Smoke: load UI → example question → cited answer or correct refusal

### 6.5 Go-live smoke (align with [`demo-script.md`](./demo-script.md))

| Check | Expected |
|-------|----------|
| `GET /health` | `status` ok (or degraded only if intentionally offline LLM); index present |
| Factual Q | ≤3 sentences + 1 citation + footer |
| Advisory Q | Refusal + one educational link |
| Performance Q | Factsheet link only (no invented returns) |
| PII sample | Privacy refusal; raw value not in logs |
| UI | Disclaimer visible; send disabled while in-flight |

---

## 7. Deploy Procedure (repeatable)

### 7.1 First production deploy

```text
1. Provision host / reverse proxy + TLS
   (samples: deploy/nginx.example.conf, deploy/mf-faq.service.example)
2. Clone release tag / SHA
3. Copy .env.example → .env; set APP_ENV=production, LLM_*, EMBEDDING_*, CORS_ORIGINS, DISCLAIMER
4. Create venv; pip install -r backend/requirements.txt
5. Ensure CORPUS_DIR / INDEX_DIR writable; build index:
     PYTHONPATH=backend python scripts/ingest.py
6. Build frontend:
     Option A: .\scripts\build.ps1 -ApiBase https://api.example.com
     Option B: .\scripts\build.ps1   (empty VITE_API_BASE)
7. Start API (no --reload):
     Option A: .\scripts\start.ps1
     Option B: .\scripts\start.ps1 -ServeFrontend
     (bash: ./scripts/start.sh [--frontend])
   Production startup refuses CORS *, missing index, missing LLM (unless ALLOW_OFFLINE_LLM),
   and hashing/tfidf index (unless ALLOW_FALLBACK_EMBEDDINGS). /docs is off.
8. Smoke: .\scripts\smoke.ps1  (or ./scripts/smoke.sh) + optional .\scripts\test.ps1 on staging
9. Point DNS / open UI to users
```

### 7.2 App-only release (no corpus change)

```text
1. Deploy new API/UI build (same SHA promotion from staging)
2. Keep existing data/index/active/
3. Restart API; verify /health
4. UI smoke: one factual + one advisory
```

### 7.3 Corpus / index release

Follow [`runbook.md`](./runbook.md) §1:

```text
1. Backup active index
2. Update cleaned corpus / registry dates
3. Ingest → atomic swap (failed embed keeps previous active)
4. Run test suite + retrieval golden
5. Smoke /ask footers show expected last_updated
```

**Critical:** Changing `EMBEDDING_BACKEND` / API key / model **requires re-ingest** before serving traffic on that process.

---

## 8. Process & Networking

| Item | Recommendation |
|------|----------------|
| Process manager | systemd, NSSM, or platform app service — restart on failure |
| Reverse proxy | nginx/Caddy/cloud LB — TLS termination |
| Health check | `GET /health` (treat `index=missing` as fail for prod) |
| Timeouts | Allow enough for LLM round-trip on `/ask` (e.g. 30–60s proxy read timeout) |
| Rate limits | Optional at proxy (protect LLM spend); not required for internal demo |
| Logs | Structured app logs with PII redaction filter installed at startup |
| OpenAPI | Disabled automatically when `APP_ENV=production` (`docs_url=None`) |
| Same-origin UI | `SERVE_FRONTEND=true` + `frontend/dist` (or nginx static + proxy; see `deploy/`) |
| Start scripts | `scripts/start.ps1` / `start.sh` (prod); `scripts/dev.*` (local reload only) |
| Smoke | `scripts/smoke.ps1` / `smoke.sh` against a running API |

---

## 9. Rollback

| Failure | Action |
|---------|--------|
| Bad API/UI build | Redeploy previous git SHA; restart process; keep index |
| Bad index after successful swap | Restore `data/index/backup-YYYYMMDD/` over `active/` (or re-ingest last-known-good corpus); restart if process caches paths |
| Failed ingest mid-flight | No action — staging swap aborts; previous active remains |
| Embedder mismatch / empty retrieval | Revert env to previous embedding settings **or** re-ingest with new settings; never mix |
| Advice leakage / compliance P0 | Take UI/API out of rotation; fix + Phase 6 suite green before re-enable |

---

## 10. Post-Deploy Operations

| Cadence | Action |
|---------|--------|
| On AMC disclosure change | Re-ingest per runbook; refresh `facts_as_of` |
| On adding scheme/topic | Registry → cleaned JSON → aliases/intent → ingest → golden fixtures → tests ([`runbook.md`](./runbook.md) §§2–3) |
| On embedding/LLM vendor change | Update env → re-ingest if embeddings change → staging smoke |
| Stale answers | Footer dates are the signal; ops policy decides refresh window (no hard API block today) |

Incident first-checks: [`runbook.md`](./runbook.md) §5 · [`edgecases.md`](./edgecases.md).

---

## 11. Security & Compliance (deploy-time)

| Control | Requirement |
|---------|-------------|
| Secrets | Env/secret store only; rotate API keys out-of-band |
| PII | Guard before RAG; never persist PAN/Aadhaar/accounts/OTP/email/phone |
| Logging | Confirm redacting filter active; no raw PII in log drains |
| CORS | Explicit allowlist — no `*` in production |
| Content | No investment advice; no return calculations; citations from child `source_url` only |
| Disclaimer | Banner + response field must match exact string |
| Sessions | No server-side chat history (single-session browser memory) |

---

## 12. Success Criteria (deployed system)

Aligned with project Definition of Done + Phase 6 success table:

1. Five HDFC schemes answerable for core factual topics from the live index.  
2. Live pipeline matches architecture order: PII → intent → RAG/refuse/performance → format.  
3. UI shows welcome, three examples, permanent disclaimer; Q&A via `/ask` only.  
4. Automated checks green on the release candidate.  
5. Ops can re-ingest and roll back using runbook + this plan.  
6. Known limitations documented ([`known-limitations.md`](./known-limitations.md)).

---

## 13. Risk Register (deploy-specific)

| Risk | Impact | Mitigation |
|------|--------|------------|
| Prod embedder ≠ index meta | Empty/wrong retrieval | Always re-ingest after embedding config change; check `meta.json` in smoke |
| Missing LLM key in prod | Degraded extractive answers | Require `LLM_API_KEY` for prod go-live; `/health` llm status |
| CORS / `VITE_API_BASE` mismatch | UI cannot call API | Same-origin proxy **or** matching origin + base URL checklist |
| Successful bad swap | Wrong facts live | Backup before major refresh; golden tests before promote |
| Key leak via image/logs | Security incident | `.dockerignore`/build excludes `.env`; PII filter; rotate keys |
| Stale corpus | Compliance/accuracy | Footer visibility + scheduled re-ingest notes in README |

Broader build risks: [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) Risk Register.

---

## 14. Document Map

| Doc | Role |
|-----|------|
| [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) | Build order; M4 ship gate |
| [`architecture.md`](./architecture.md) | Runtime flows & schema |
| [`runbook.md`](./runbook.md) | Re-ingest, add scheme/topic, incidents |
| [`demo-script.md`](./demo-script.md) | Post-deploy / handoff smoke |
| [`known-limitations.md`](./known-limitations.md) | What production will not do |
| [`embeddingstrategy.md`](./embeddingstrategy.md) | Production embedder choice |
| [`retrievalstrategy.md`](./retrievalstrategy.md) | Hybrid RRF / filter contract |
| [`deploymentplan.md`](./deploymentplan.md) | This document — how to put M4 in production |
| [`deploy-railway-vercel.md`](./deploy-railway-vercel.md) | Railway API + Vercel UI walkthrough |
| Root [`README.md`](../README.md) | Cold-start setup |
