# Phase-wise Implementation Plan

Mutual Fund FAQ Assistant (Facts-Only Q&A)  
Based on [`architecture.md`](./architecture.md) and [`problemstatement.md`](./problemstatement.md).

---

## Plan at a Glance

| Phase | Name | Goal | Depends on |
|-------|------|------|------------|
| **0** | Foundations | Repo, stack, env, docs skeleton | — |
| **1** | Corpus & Indexing | Curated HDFC corpus + vector index | 0 |
| **2** | Core Guards & Intent | PII guard, intent routing, refusals | 0 |
| **3** | RAG Pipeline | Retrieve → generate → cite → format | 1, 2 |
| **4** | Thread API | ~~Multi-thread chat backend~~ | — **Skipped** |
| **5** | Minimal UI | Welcome, examples, disclaimer; single-session chat via `/ask` | 3 |
| **6** | Hardening & QA | Compliance tests, edge cases, polish | 5 |
| **7** | Docs & Handoff | README, limitations, runbook — **Complete** | 6 |

```mermaid
flowchart LR
    P0[Phase 0<br/>Foundations] --> P1[Phase 1<br/>Corpus]
    P0 --> P2[Phase 2<br/>Guards]
    P1 --> P3[Phase 3<br/>RAG]
    P2 --> P3
    P3 --> P5[Phase 5<br/>UI]
    P5 --> P6[Phase 6<br/>Hardening]
    P6 --> P7[Phase 7<br/>Docs]
```

**Scope note:** Multi-thread chat backend (**Phase 4**) is **out of scope**. The product uses a single-session UI calling `POST /ask` (Phase 3).

---

## Phase 0 — Foundations

**Goal:** Project skeleton ready for ingest, API, and UI work without blocking later phases.

### Tasks

1. Initialize repository structure (e.g. `backend/`, `frontend/`, `data/`, `scripts/`, `docs/`).
2. Choose and lock stack (recommended lightweight defaults):
   - Backend: Python (FastAPI) *or* Node (Express/Fastify)
   - Vector store: Chroma / FAISS / SQLite-vec (local-first)
   - Embeddings + LLM: configurable via env (OpenAI-compatible or local)
   - Frontend: simple React/Vite *or* single HTML+JS page
3. Add `.env.example` for API keys, model names, corpus paths (no secrets committed).
4. Define shared response schema (from architecture §11):
   - `type`, `text`, `citation`, `last_updated`, `disclaimer`, `thread_id`
5. Add project scripts placeholders: `ingest`, `dev`, `test`.
6. Wire lint/format baseline and a minimal health endpoint (`GET /health`).

### Deliverables

- Runnable empty app (API + optional UI shell)
- `.env.example`, folder layout, shared types/schema
- Docs already present: problem statement, architecture, this plan

### Exit criteria

- [x] `dev` starts API and returns healthy
- [x] Response JSON schema documented and shared between backend modules
- [x] No secrets in git

**Phase 0 status:** Complete — FastAPI + Vite shell, `.env.example`, shared `ResponsePayload`, scripts (`dev` / `test` / `ingest` placeholder).

---

## Phase 1 — Corpus Definition & Indexing Pipeline

**Goal:** Offline pipeline that produces a searchable, metadata-rich **parent/child** index for the five HDFC schemes, per [`chunkingstrategy.md`](./chunkingstrategy.md).

### Tasks

1. **Source registry**
   - Register seed Groww URLs for:
     - HDFC Mid Cap, Small Cap, Large Cap, Silver ETF FoF, Multi Cap (Direct Growth)
   - Add official citation targets: HDFC AMC factsheets / scheme pages, AMFI, SEBI education links
   - Domain allowlist + `source_trust` (`sebi` | `amfi` | `amc` | `seed_groww`)
2. **Fetch & clean**
   - Fetch allowed URLs (respect robots/ToS; prefer manual download of PDFs/factsheets where scraping is fragile)
   - Normalize text; strip nav/boilerplate/cookie chrome
3. **Efficient chunking (required — see chunkingstrategy.md)**
   - **Split algorithm (priority):** heading/label → table-aware row extract → label windows → fixed window **last resort only** (200 tok / stride 150)
   - **Child size:** target **80–256** tokens; hard max **320**; min **40** (else merge same-topic)
   - **Parent size:** target **400–800** tokens; hard max **1024**
   - **Overlap:** **0** between discrete topics; **32–64** tokens only on forced sentence splits; never split mid-number / mid-table-row
   - **Topics:** `expense_ratio`, `exit_load`, `min_sip`, `min_lump_sum`, `elss_lock_in`, `riskometer`, `benchmark`, `statements_process`
   - **Parent–child:** index children; store parents by `parent_id` for small-to-big generation
   - **Performance tables:** mark `is_performance_only: true`; do not use for FACTUAL RAG
   - Each child metadata: `chunk_id`, `parent_id`, `scheme_id`, `scheme_aliases`, `topic`, `text`, `source_url`, `source_trust`, `last_updated`, `doc_type`, `split_method`, `token_count`, `is_performance_only`
4. **Dedup / upsert / `chunk_id`**
   - `chunk_id = hash(scheme_id|topic|source_url|text_fingerprint)`
   - At most one authoritative child per `(scheme_id, topic)` — prefer higher trust (AMC/AMFI/SEBI over Groww seed)
   - Ingest into **staging** → validate → **atomic swap** to active; abort swap on embed/validation failure
5. **Citation policy**
   - Prefer AMC / AMFI / SEBI URLs as `source_url` for answers
   - Treat Groww pages as seed/reference for discovery, not primary authority when an official link exists
6. **Dual index (dense + BM25)**
   - Embed **children** → dense vector store
   - Build BM25/keyword index on child text (+ topic labels)
   - Persist parent docs for expand-at-query-time
7. **Ingest CLI + quality report**
   - `scripts/ingest` rebuilds idempotently via upsert/`chunk_id`
   - Log chunk counts per scheme/topic; avg child tokens; dup rate; coverage matrix
   - Fail ingest if required metadata incomplete or coverage drops below threshold

### Deliverables

- `data/corpus/` (raw + cleaned) and `data/index/` (dense + BM25 + parent store)
- Chunker module implementing size/overlap/split rules
- Ingest script + source registry + `config` defaults from chunkingstrategy §13
- Inventory/coverage report artifact
- Sample query script: hybrid retrieve top-k for a known factual question

### Exit criteria

- [x] All 5 schemes represented with key topics populated where available (coverage report)
- [x] ≥90% of children in 80–256 token band; none over 320 without forced-split audit *(curated facts expanded via `scripts/fine_tune_corpus.py`)*
- [x] Every child has complete required metadata; 0 orphan `parent_id`s
- [x] 0 duplicate `chunk_id`; ≤1 authoritative child per `(scheme_id, topic)`
- [x] Manual smoke: “expense ratio HDFC Large Cap” returns correct scheme/topic child
- [x] No third-party blog sources in the authoritative citation set
- [x] Staging swap verified (failed embed keeps previous index)

**Phase 1 status: COMPLETE (closed)**

| Item | Result |
|------|--------|
| Corpus | 5 HDFC schemes researched + chunked (raw AMC markdown + cleaned JSON) |
| Index | `data/index/active/` — 45 children, 45 parents, BM25 + dense |
| Embeddings | Per [`embeddingstrategy.md`](./embeddingstrategy.md): prefixed child embed; **dense vectors stored** (`hashing_local_v1` 384-d offline because `.env` API keys are empty; set `EMBEDDING_API_KEY` and re-run ingest for `text-embedding-3-small`) |
| Smoke | 10/10 expense+exit queries across schemes |
| Tests | Ingest / splitter / embedding suites green |

Next: **Phase 2** — PII guard, intent classifier, refusals.

### Suggested phase flow

```mermaid
flowchart LR
    Reg[Source registry] --> Fetch[Fetch / import]
    Fetch --> Clean[Clean]
    Clean --> Split[Heading / table / label]
    Split --> PC[Parent + child emit]
    PC --> Upsert[chunk_id upsert staging]
    Upsert --> Dense[Dense embed]
    Upsert --> BM25[BM25 index]
    Dense --> Val[Coverage / schema gates]
    BM25 --> Val
    Val --> Swap[Atomic swap]
    Swap --> Smoke[Hybrid smoke tests]
```

---

## Phase 2 — Privacy Guard, Intent Classifier & Refusals

**Goal:** Every message is gated before RAG; advisory and PII paths never reach generation with unsafe behavior.

### Tasks

1. **PII guard**
   - Detect: PAN, Aadhaar, account numbers, OTP, email, phone
   - On match: block pipeline; do not persist raw PII; return `privacy_refusal`
2. **Intent classifier**
   - Labels: `FACTUAL` | `ADVISORY` | `PERFORMANCE` | `OUT_OF_SCOPE` | (PII handled upstream)
   - Start with rules/keywords + light LLM classify; keep deterministic tests
3. **Refusal handler (ADVISORY / OUT_OF_SCOPE)**
   - Polite wording
   - Reinforce facts-only policy
   - Exactly one educational link (AMFI or SEBI)
4. **Performance path**
   - Do not compute returns or comparisons
   - Return official factsheet link only + footer when date known
5. **Unit tests** for mapping table in architecture §5

### Deliverables

- `pii_guard`, `intent_classifier`, `refusal_handler` modules
- Fixture queries covering advice, returns, PII, factual, out-of-scope

### Exit criteria

- [x] “Should I invest…?” → refusal + educational link
- [x] “Which fund is better?” → refusal + educational link
- [x] “5-year returns…” → factsheet link only (no numbers invented)
- [x] PII sample → privacy refusal; raw value absent from logs/store
- [x] Factual sample → labeled `FACTUAL` (ready for Phase 3)

**Phase 2 status:** Complete — `app/guards/` (PII → intent → refuse/performance), `POST /gate`, fixtures + unit tests (`tests/test_phase2_guards.py`).

---

## Phase 3 — RAG Orchestrator & Response Formatter

**Goal:** End-to-end factual answers via **hybrid + filtered** retrieval, parent expand, generate, post-check, single **child** citation + footer.

**Retrieval design:** Follow [`retrievalstrategy.md`](./retrievalstrategy.md) (query embed must match active `meta.json`; RRF `k=60`, `child_top_k=5`; soft topic retry; parent expand ≤1500 tok). Builds on Phase 2 `gate_message` → FACTUAL only.

### Tasks

1. **Query understanding for retrieval**
   - Detect `scheme_id` (including aliases) and topic cues from the user message
   - Build metadata filters: `scheme_id`, optional `topic`, `is_performance_only == false` on FACTUAL
2. **Hybrid RAG orchestrator**
   - Dense embed query + BM25 query in parallel → **RRF** fusion (`rrf_k=60`, `child_top_k=5`)
   - Apply metadata filters before/with search; drop wrong-scheme hits when scheme was detected
   - Low-relevance / empty hit → `OUT_OF_SCOPE` refusal path
   - **Parent expand:** load parents for top children; cap context (~1500 tokens)
3. **Facts-only LLM prompt**
   - Use expanded parent context only; do not invent
   - Ban advice / better-worse language
   - Target ≤3 sentences
   - Number support-check against child (then parent) text
4. **Citation selector**
   - Choose **exactly one** `source_url` from the winning **child** (never model-invented URLs)
   - Prefer higher `source_trust` when ties
5. **Response formatter / post-checks**
   - Cap at 3 sentences (trim or one repair pass; max 1 repair)
   - Enforce single citation
   - Append `Last updated from sources: <date>`
   - Attach disclaimer string
6. **Unified pipeline entry**
   - Order: PII → Intent → (Refuse | Performance | RAG) → Format
7. **Integration tests** for factual FAQ topics (expense ratio, exit load, SIP, riskometer, benchmark, statements process) plus wrong-scheme and hybrid keyword cases (`exit load`, `TER`)

### Deliverables

- Working `ask(query) → ResponsePayload` without UI
- Hybrid retriever + filter + parent-expand modules
- Prompt templates + formatter utilities
- Golden-question test set (pass/fail) with retrieval labels

### Exit criteria

- [x] Factual answers ≤3 sentences, one citation, footer present
- [x] No advisory phrasing in golden set
- [x] Unknown scheme / empty retrieval → polite OOS + educational link
- [x] Scheme detected → top child matches `scheme_id` on golden scheme queries
- [x] Keyword FAQ terms hit via BM25 path (not dense-only regressions)
- [x] Payload matches architecture schema

**Phase 3 status:** Complete — `app/rag/` (detect → hybrid RRF → parent expand → generate/format), `ask()` + `POST /ask`, golden fixtures in `tests/test_phase3_rag.py`. Chat LLM defaults to **Groq** (`LLM_BASE_URL=https://api.groq.com/openai/v1`); offline extractive generator when `LLM_API_KEY` unset. Embeddings stay separate (Groq is chat-only).

### Pipeline order (must match architecture §4)

```mermaid
flowchart TD
    M[Message] --> PII --> Intent
    Intent -->|ADVISORY / OOS| Refuse
    Intent -->|PERFORMANCE| Factsheet
    Intent -->|FACTUAL| Det[Detect scheme + topic]
    Det --> Hyb[Filter + dense + BM25 + RRF]
    Hyb --> Par[Parent expand]
    Par --> RAG[LLM]
    Refuse & Factsheet & RAG --> Format[Formatter]
    Format --> Out[ResponsePayload]
```

---

## Phase 4 — Multi-Thread Chat API — **SKIPPED**

**Status:** Not required. Do **not** implement thread store, `/threads` CRUD, or multi-conversation persistence.

Single-session chat is enough: UI (Phase 5) calls Phase 3 `POST /ask` with optional ephemeral `thread_id` in the payload schema only (no server-side history).

### Exit criteria

- [x] N/A — phase cancelled by product scope

---

## Phase 5 — Minimal Chat UI

**Goal:** Clean, user-friendly single-session interface meeting product UI requirements (no thread sidebar).

### Tasks

1. **Shell**
   - Persistent banner: **“Facts-only. No investment advice.”**
   - Welcome message
   - Three example questions (click → send or prefill)
2. **Chat pane** (single session in browser memory)
   - User / assistant bubbles
   - Render citation as link
   - Show `Last updated from sources: <date>`
3. **Wire to API**
   - `POST /ask` per user message (Phase 3)
   - No thread list / create / switch
4. **Empty / loading / error states** (minimal, clear)

### Example questions (suggested)

1. What is the expense ratio of HDFC Large Cap Fund Direct Growth?  
2. What is the exit load for HDFC Mid Cap Fund Direct Growth?  
3. What is the minimum SIP amount for HDFC Small Cap Fund Direct Growth?  

### Deliverables

- Deployable frontend talking to `POST /ask`
- UI checklist adapted from architecture §9 (threads optional / omitted)

### Exit criteria

- [x] Welcome + 3 examples + disclaimer visible on load
- [x] Single-session Q&A works in browser via `/ask`
- [x] Citations clickable; footer visible on answers and refusals where applicable
- [x] Usable on desktop and narrow mobile width

**Phase 5 status:** Complete — Stitch-based React UI (`frontend/`) calling `POST /ask`; sticky disclaimer; examples; loading/error states; no thread sidebar.

---

## Phase 6 — Hardening, Compliance QA & Polish

**Goal:** Meet success criteria under adversarial and edge inputs.

### Tasks

1. **Compliance test suite**
   - Advisory refusal quality
   - Performance link-only behavior
   - Citation count = 1
   - Sentence count ≤ 3
   - Footer always present on factual answers
2. **Retrieval & chunk quality (metrics from chunkingstrategy §11)**
   - Measure and gate: Coverage, **Precision@5 ≥ 0.80**, **scheme accuracy@1 ≥ 0.95**, **topic accuracy@1 ≥ 0.90**, dup rate = 0, answer support rate ≥ 0.95
   - Calibrate dense similarity floor + RRF/`top_k`; tune BM25 boost if keyword topics lag
   - Adjust child size/overlap only if metrics fail — keep heading/table-first splitter
   - Fix missing/wrong topic chunks; re-run ingest staging swap
3. **Security / privacy review**
   - Confirm PII patterns; redaction in logs
   - No collection of email/phone beyond incidental detection
4. **UX polish**
   - Clear refusal copy; consistent disclaimer
   - Disable send while in-flight; handle API failures
5. **Optional:** scheduled re-ingest notes / stale `last_updated` warning in README

### Deliverables

- Automated test suite (unit + API + a few E2E happy paths)
- Bugfix list closed for P0 compliance issues
- Known limitations list drafted for Phase 7

### Exit criteria

- [x] All architecture success mappings (§13) demonstrably pass
- [x] Golden set green in CI or local `test` script
- [x] No P0 open on advice leakage or missing citations

### Success criteria checklist

| Criterion | How verified |
|-----------|----------------|
| Accurate factual retrieval | Golden questions match corpus; Precision@5 / scheme@1 gates |
| Facts-only responses | Advisory suite always refuses |
| Valid source citations | Assert single URL per answer |
| Proper refusal of advisory queries | Fixed copy + educational link |
| Clean minimal UI | Manual UI checklist |

**Phase 6 status:** Complete — compliance + retrieval metric gates (`tests/test_phase6_*.py`, `app/eval/metrics.py`); PII log filter; performance footer when dated; known limitations draft (`docs/known-limitations.md`); README re-ingest notes.

---

## Phase 7 — Documentation & Handoff

**Goal:** Deliver README and operational clarity required by the problem statement.

### Tasks

1. **README**
   - Setup (env, install, ingest, run)
   - Selected AMC (HDFC) and scheme list with seed URLs
   - Architecture overview (link to `architecture.md`)
   - Known limitations (architecture §14 + Phase 6 findings)
2. **Disclaimer snippet** called out for reuse:  
   `Facts-only. No investment advice.`
3. **Runbook**
   - How to re-ingest / refresh `last_updated`
   - How to add a new scheme or topic chunk
4. **Final demo script**
   - Factual Q → cited answer  
   - Advisory Q → refusal  
   - Performance Q → factsheet  
   - Single-session UI via `/ask` (no multi-thread)

### Deliverables

- Complete `README.md`
- Demo script / checklist
- Docs cross-links: problem statement ↔ architecture ↔ this plan

### Exit criteria

- [x] New developer can run ingest + app from README alone
- [x] Limitations and non-goals are explicit
- [x] Demo covers all success criteria in &lt;15 minutes

**Phase 7 status:** Complete — root [`README.md`](../README.md) (cold-start Win/bash, schemes, architecture sketch, limitations); ops [`runbook.md`](./runbook.md); demo [`demo-script.md`](./demo-script.md); known limitations finalized; `scripts/dev.sh --frontend` parity with `dev.ps1 -Frontend`.

---

## Cross-Cutting Standards (All Phases)

| Area | Standard |
|------|----------|
| Content | No investment advice; no return calculations; no peer “better/worse” |
| Sources | Official AMC / AMFI / SEBI preferred for citations |
| Response shape | ≤3 sentences; exactly 1 citation; last-updated footer |
| Privacy | Never store PAN, Aadhaar, accounts, OTPs, email, phone |
| Sessions | Single-session UI; no multi-thread backend (Phase 4 skipped) |
| Config | Secrets only via env; document in `.env.example` |

---

## Suggested Milestone Schedule

| Milestone | Phases included | Demo-able outcome |
|-----------|-----------------|-------------------|
| **M1 — Knowledge ready** | 0–1 | Retrieval smoke over HDFC corpus |
| **M2 — Safe answers (CLI)** | 2–3 | Facts + refusals via API/CLI |
| **M3 — Product surface** | 5 | Single-session UI + disclaimer via `/ask` |
| **M4 — Ship** | 6–7 | Tests green + README + demo |

*(Durations intentionally omitted—scale to team size; keep phase order.)*

---

## Risk Register

| Risk | Impact | Mitigation |
|------|--------|------------|
| Fragile HTML scrape / Groww layout changes | Stale or empty corpus | Prefer AMC PDFs/factsheets; version snapshots under `data/` |
| LLM invents numbers | Compliance failure | Context-only prompt + child/parent support-check; refuse if unsupported |
| Classifier misses advisory phrasing | Advice leakage | Broad refusal keywords + LLM second pass + regression tests |
| Citation points to Groww only | Weak authority | Trust-rank demotion; one child per (scheme, topic) |
| Duplicate / bloated chunks | Bad retrieval | Stable `chunk_id` upsert + size gates + staging swap |
| Dense-only misses exact terms | Wrong/empty hits | Hybrid BM25 + RRF mandatory |
| Wrong scheme in top-k | Misleading facts | Metadata `scheme_id` filter + aliases |
| PII in logs | Privacy breach | Guard before any persist; redacted structured logging on refuse |

---

## Definition of Done (Project)

The project is done when:

1. ~~Five HDFC Direct Growth schemes are queryable for core factual topics.~~  
2. ~~Query pipeline matches architecture §4 (PII → intent → RAG/refuse/performance → format).~~  
3. ~~UI shows welcome, three examples, permanent disclaimer, and single-session Q&A (no multi-thread).~~  
4. ~~Automated checks cover advice refusal, citation, length, and PII.~~  
5. ~~README documents setup, AMC/schemes, RAG architecture, and known limitations.~~ (+ runbook + demo)

**Project status:** Done for planned scope (Phases 0–3, 5–7; Phase 4 skipped).

---

## Document Map

| Doc | Role |
|-----|------|
| [`problemstatement.md`](./problemstatement.md) | Why / what / constraints |
| [`architecture.md`](./architecture.md) | How the system flows |
| [`chunkingstrategy.md`](./chunkingstrategy.md) | Efficient chunk size, split, parent–child, hybrid, metrics |
| [`embeddingstrategy.md`](./embeddingstrategy.md) | What/when/how to embed children (`text-embedding-3-small` + TF-IDF fallback) |
| [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) | When / in what order to build |
| [`runbook.md`](./runbook.md) | Re-ingest, add scheme/topic |
| [`deploymentplan.md`](./deploymentplan.md) | Environments, ship checklist, deploy / rollback |
| [`deploy-railway-vercel.md`](./deploy-railway-vercel.md) | Railway API + Vercel UI |
| [`demo-script.md`](./demo-script.md) | &lt;15 min handoff demo |
| [`known-limitations.md`](./known-limitations.md) | Ship limitations & non-goals |
| [`edgecases.md`](./edgecases.md) | Corner cases & resolutions |
