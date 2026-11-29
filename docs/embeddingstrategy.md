# Embedding Strategy (Chunked Corpus)

Best-fit embedding approach for the facts-only HDFC FAQ RAG, using children produced by [`chunkingstrategy.md`](./chunkingstrategy.md).

---

## 1. Recommendation (short)

| Choice | Decision |
|--------|----------|
| **What to embed** | **Child chunks only** (not parents, not raw pages) |
| **Primary model** | **`text-embedding-3-small`** (OpenAI-compatible API) |
| **Offline neural** | **`all-MiniLM-L6-v2`** when `sentence-transformers` is installed |
| **Offline dense (no deps)** | **`hashing_local`** signed feature-hashing (384-d) |
| **Last-resort fallback** | Local **TF-IDF** (`tfidf_local`) |
| **Always keep** | **BM25 + dense hybrid** with **RRF** (`k=60`) |
| **When** | Offline at **`scripts/ingest.py`**; query embeds once per user question |
| **Cache** | By `chunk_id` + `model` + content fingerprint — skip unchanged children |

**Why this model:** Small curated corpus (~40–50 factual children). `text-embedding-3-small` is cheap, strong on short FAQ text, and matches the project’s OpenAI-compatible config. Larger models (`text-embedding-3-large`, voyage, etc.) add cost/latency with little gain at this corpus size.

---

## 2. What gets embedded

```mermaid
flowchart LR
    Raw[Raw / cleaned docs] --> Split[Chunker]
    Split --> Child[Child 80–256 tok]
    Split --> Parent[Parent store]
    Child --> Pref[Prefix + embed]
    Pref --> Dense[(Dense vectors)]
    Child --> BM25[(BM25 index)]
    Parent -.->|query expand only| LLM
```

| Layer | Embed? | Reason |
|-------|--------|--------|
| **Child** (`topic` + fact text) | **Yes** | Retrieval unit; one citation URL |
| **Parent** | **No** | Loaded after retrieve for generation context |
| Performance-only children | **Yes (index)** but **filtered out** on FACTUAL queries | Keeps PERFORMANCE path available later |
| Full factsheets / holdings tables | **No** as whole docs | Already rejected by chunking rules |

---

## 3. Embedding input format

Do **not** embed raw child text alone. Use a structured prefix so dense search separates schemes/topics:

```text
topic={topic}; scheme={scheme_id}; aliases={alias1|alias2}; {child.text}
```

Example:

```text
topic=expense_ratio; scheme=hdfc_large_cap_direct_growth; aliases=hdfc large cap|large cap direct growth; Expense Ratio. TER … 0.99 …
```

**Rules:**

- Truncate to model max tokens if needed, but children are already ≤320 words — safe for `text-embedding-3-small`.  
- Never split mid-number / mid-`%` (chunker already enforces).  
- One vector per `chunk_id`.

---

## 4. Model matrix

| Backend | Model ID | When to use |
|---------|----------|-------------|
| **`openai`** (primary) | `text-embedding-3-small` | `EMBEDDING_API_KEY` or `LLM_API_KEY` set |
| **`local_minilm`** | `sentence-transformers/all-MiniLM-L6-v2` | Package installed; offline neural |
| **`hashing_local`** | `hashing_local_v1` (384-d) | No API / no ST — still real dense vectors |
| **`tfidf_local`** | in-process TF-IDF | Explicit last resort only |

Env (see `.env.example`):

```env
EMBEDDING_BACKEND=auto   # auto | openai | local_minilm | hashing_local | tfidf_local
EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=https://api.openai.com/v1
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_BATCH_SIZE=64
```

`auto` = OpenAI if key → MiniLM if installed → hashing_local dense.

---

## 5. Lifecycle

### Ingest (offline)

1. Chunk → validate coverage.  
2. Build embed strings for each child.  
3. Load embedding cache (`data/index/embedding_cache.json`).  
4. Embed only **new/changed** `chunk_id`s (fingerprint mismatch).  
5. Write dense vectors + BM25 + parents to **staging**.  
6. Run 10-query hybrid smoke.  
7. **Atomic swap** to `data/index/active/`. On embed API failure → **abort swap**.

### Query (runtime — Phase 3)

1. Detect `scheme_id` / topic → metadata filter.  
2. Embed **query** with the **same model** as the active index (`meta.embedding_model`).  
3. Dense top-n + BM25 top-n → **RRF**.  
4. Exclude `is_performance_only` on FACTUAL.  
5. Expand parents → generate → cite **child** URL.

```mermaid
sequenceDiagram
    participant I as Ingest
    participant C as Cache
    participant API as Embedding API
    participant VS as Active index
    participant Q as Query path

    I->>C: lookup chunk_id+model+fingerprint
    alt cache miss
        I->>API: batch embed children
        API-->>I: vectors
        I->>C: upsert cache
    end
    I->>VS: staging dense + BM25 → swap
    Q->>API: embed user query (same model)
    Q->>VS: hybrid RRF on children
```

---

## 6. Storage layout

```text
data/index/
  active/
    children.json
    parents.json
    bm25.json
    dense_vectors.json      # neural or empty
    dense_tfidf.json        # always built as BM25 companion / fallback
    meta.json               # embedding_backend, embedding_model, dim, …
    coverage_report.json
  embedding_cache.json      # durable across ingests
```

### `dense_vectors.json` (neural)

```json
{
  "backend": "openai",
  "model": "text-embedding-3-small",
  "dimensions": 1536,
  "metric": "cosine",
  "ids": ["chunk_id…"],
  "vectors": [[0.01, …]]
}
```

### Cache record

```json
{
  "chunk_id": "…",
  "model": "text-embedding-3-small",
  "fingerprint": "sha256…",
  "vector": [0.01, …]
}
```

Fingerprint = hash of embed input string (prefix + text).

---

## 7. Hybrid retrieval policy

| Channel | Role |
|---------|------|
| Dense (`text-embedding-3-small` or TF-IDF) | Paraphrase (“what’s the TER?”) |
| BM25 | Exact labels (`exit load`, `SIP`, `riskometer`) |
| RRF | Fuse ranks (`rrf_k=60`, `child_top_k=5`) |
| Metadata filters | `scheme_id`, `topic`, drop performance-only |

**Never** replace BM25 with dense-only — MF FAQ terms are keyword-heavy.

---

## 8. Quality gates (embedding-specific)

| Gate | Target |
|------|--------|
| Active `meta.embedding_model` matches query embedder | Always |
| 10-query smoke (expense + exit × 5 schemes) | 10/10 |
| Cache hit rate on re-ingest with no text changes | ~100% |
| Embed failure | No active swap |
| Dimension consistency across all vectors | Single `dimensions` in meta |

Phase 6: Precision@5 ≥ 0.80, scheme accuracy@1 ≥ 0.95 (same as chunkingstrategy §11).

---

## 9. Anti-patterns (avoid)

- Embedding whole Groww/AMC HTML pages  
- Embedding parents instead of children  
- Mixing vectors from two models in one active index  
- Dense-only retrieval  
- Re-embedding every child on every ingest when text unchanged  
- Using LLM chat embeddings / undocumented local dims without recording `meta.model`

---

## 10. Implementation map

| Piece | Location |
|-------|----------|
| Strategy (this doc) | `docs/embeddingstrategy.md` |
| Embed API + cache + prefix | `backend/app/ingest/embeddings.py` |
| Persist dense + BM25 | `backend/app/ingest/store.py` |
| Ingest orchestration | `backend/app/ingest/pipeline.py` |
| Hybrid smoke | `backend/app/ingest/retrieve_smoke.py` |
| Config | `EMBEDDING_*` in `.env` / `app/config.py` |

---

## 11. Rollout

1. **Done (Phase 1 close):** All children embedded into `data/index/active/dense_vectors.json` with cache; BM25 hybrid smoke 10/10. Active backend follows `auto` (currently offline `hashing_local` until API key / MiniLM install).  
2. **Upgrade path:** Put a real key in `EMBEDDING_API_KEY`, run `python scripts/ingest.py` → swaps to `text-embedding-3-small` (cache miss once).  
3. **Phase 3:** Query embedder reads `meta.json` and uses the same model.  
4. **Phase 6:** Calibrate cosine floor; optionally trial `text-embedding-3-large` only if metrics stall.

---

## Document map

| Doc | Role |
|-----|------|
| [`chunkingstrategy.md`](./chunkingstrategy.md) | What to chunk |
| [`embeddingstrategy.md`](./embeddingstrategy.md) | How to embed those chunks |
| [`retrievalstrategy.md`](./retrievalstrategy.md) | How queries hybrid-retrieve + parent-expand (Phase 3) |
| [`architecture.md`](./architecture.md) | End-to-end RAG flow |
| [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) | When ingest runs |
