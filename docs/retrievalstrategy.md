# Retrieval Strategy (Query-Time RAG)

Best-fit **query → hybrid retrieve → parent expand → cite** approach for the facts-only HDFC FAQ, using the active child index from Phase 1 and the Phase 2 gate.

Depends on: [`embeddingstrategy.md`](./embeddingstrategy.md), [`chunkingstrategy.md`](./chunkingstrategy.md), [`architecture.md`](./architecture.md) §4–6.  
Implements: **Phase 3** of [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) (retrieval is not Phase 2 — Phase 2 only gates messages into this path).

---

## 1. Recommendation (short)

| Choice | Decision |
|--------|----------|
| **Entry** | Only after Phase 2 `gate_message` → `FACTUAL` + `blocked=False` |
| **Retrieve unit** | **Child** chunks (dense + BM25); never parents |
| **Query embed** | **Same model as active `meta.json`** via `embed_query` |
| **Fusion** | **RRF** (`rrf_k=60`, `child_top_k=5`) |
| **Filters** | Hard `scheme_id` when detected; soft `topic`; always `is_performance_only == false` |
| **Expand** | Parents by `parent_id`; cap **~1500** tokens |
| **Cite** | Exactly **one** URL from winning **child** (`source_trust` tie-break) |
| **Miss** | Empty / below threshold → `OUT_OF_SCOPE` refusal (same handler as Phase 2) |

**Why filters are non-negotiable:** Active index today is `hashing_local_v1` (384-d). Dense paraphrase is weak without metadata; BM25 + scheme/topic filters carry keyword FAQs. Upgrading to `text-embedding-3-small` improves dense recall but **does not** remove hybrid or filters.

---

## 2. Where retrieval sits in the pipeline

```mermaid
flowchart TD
    M[User message] --> Gate[Phase 2 gate]
    Gate -->|PII / ADVISORY / PERF / OOS| Done[ResponsePayload]
    Gate -->|FACTUAL| Det[Detect scheme_id + topic]
    Det --> Hyb[Filter → dense + BM25 → RRF]
    Hyb -->|empty / weak| OOS[OUT_OF_SCOPE refusal]
    Hyb -->|hits| Expand[Parent expand ≤1500 tok]
    Expand --> Gen[Facts-only LLM]
    Gen --> Fmt[Format + cite child + footer]
    Fmt --> Done
```

| Stage | Owner | Phase |
|-------|-------|-------|
| PII / intent / refuse / performance link | `app/guards/` | 2 (done) |
| Scheme + topic detect | `app/rag/detect.py` (new) | 3 |
| Hybrid retrieve + RRF | `app/rag/retrieve.py` (promote smoke) | 3 |
| Parent expand | `app/rag/expand.py` (new) | 3 |
| Generate / cite / format | `app/rag/generate.py`, `format.py` | 3 |
| Unified `ask()` | `app/rag/pipeline.py` | 3 |

---

## 3. Embedding contract at query time

From [`embeddingstrategy.md`](./embeddingstrategy.md) §5:

1. Load `data/index/active/meta.json` → `embedding_backend`, `embedding_model`, `embedding_dimensions`.  
2. Embed the **raw user question** with `embed_query(text, settings, meta)` — **same backend/model/dim** as ingest.  
3. Do **not** re-prefix the query with `topic=…; scheme=…` unless detect already produced those fields **and** you intentionally mirror the child prefix (optional boost; default = plain query text, filters do the hard work).  
4. Never mix vectors from two models against one active index. If meta says `hashing_local_v1`, query with hashing; if swapped to OpenAI after re-ingest, query with OpenAI.

| Active today | Query embedder |
|--------------|----------------|
| `hashing_local` / `hashing_local_v1` / 384-d | `embed_query` → hashing |
| After key + re-ingest | `text-embedding-3-small` / 1536-d |

**Smoke already proves this:** `retrieve_smoke.hybrid_search` + `embed_query` for dense path.

---

## 4. Query understanding (detect)

Run **before** search so filters shrink the candidate set.

### 4.1 Scheme detection

Reuse registry aliases (`data/registry/sources.json`) + heuristics already in `guards/refusal.detect_scheme_id`:

| Signal | Action |
|--------|--------|
| Alias / name match | Hard filter `scheme_id == detected` |
| No scheme | Leave filter open; rely on RRF + wrong-scheme post-check |
| Other AMC (ICICI, SBI, …) | Should already be `OUT_OF_SCOPE` at Phase 2 — if leaked, refuse |

### 4.2 Topic detection

Map cue phrases → canonical topics (same set as chunking):

| Cue examples | `topic` |
|--------------|---------|
| expense ratio, TER, total expense | `expense_ratio` |
| exit load, redemption load | `exit_load` |
| min SIP, SIP amount | `min_sip` |
| lump sum, minimum investment | `min_lump_sum` |
| lock-in, ELSS | `elss_lock_in` |
| riskometer, risk level | `riskometer` |
| benchmark | `benchmark` |
| statement, capital gains | `statements_process` |

**Soft topic rule:** Prefer filter `topic == mapped`. If that yields **zero** hits, **relax topic** once (keep scheme + non-performance) and re-RRF. Do not invent a topic.

### 4.3 Performance-only

On FACTUAL path always:

```text
is_performance_only == false
```

Performance questions never reach this module (Phase 2 → factsheet link).

---

## 5. Hybrid search algorithm

Promote and harden `backend/app/ingest/retrieve_smoke.py` → runtime `app/rag/retrieve.py`.

### 5.1 Steps

```text
1. allowed = children where
     is_performance_only == false
     AND (scheme_id is None OR child.scheme_id == scheme_id)
     AND (topic is None OR child.topic == topic)

2. dense_hits  = cosine(query_vector, dense_vectors) ∩ allowed   # top_n ≈ 50
3. bm25_hits   = BM25(query) ∩ allowed, score > 0               # top_n ≈ 50
4. fused       = RRF(dense_hits, bm25_hits, k=60)               # top_k = 5
5. if topic filter emptied allowed → retry step 1–4 without topic
6. if fused empty OR top score < accept_floor → OOS
7. wrong-scheme guard: if scheme detected and top.scheme_id ≠ detected → drop / hard re-filter
```

### 5.2 RRF

\[
\mathrm{score}(d)=\sum_{r\in\{\mathrm{dense},\mathrm{bm25}\}}\frac{1}{k+\mathrm{rank}_r(d)}
\quad k=60
\]

Equal channel weights initially. If keyword topics (`exit load`, `SIP`) lag after OpenAI upgrade, optionally weight BM25 ranks ×1.2 (Phase 6 tune).

### 5.3 Channel roles (unchanged from embedding policy)

| Channel | Wins on |
|---------|---------|
| **Dense** | Paraphrase (“what’s the TER for large cap?”) |
| **BM25** | Exact labels (`exit load`, `riskometer`, `SIP`) |
| **Both** | Always — **never dense-only** |

With `hashing_local`, expect BM25 + filters to dominate; dense still participates for partial token overlap.

---

## 6. Acceptance / miss policy

Exact floors calibrate in Phase 6; Phase 3 ships conservative defaults:

| Check | Default (v1) | On fail |
|-------|--------------|---------|
| Empty fused list | — | OOS refusal |
| Top RRF score | Require ≥ `1/(60+1)` from ≥1 channel (any hit) until Phase 6 | OOS if zero |
| Dense cosine floor | Record per model in meta later; **off** for hashing_local v1 | Exclude hit |
| Scheme mismatch @1 | Detected scheme ≠ top child | Drop hit / hard re-query |
| Topic mismatch after soft retry | Still no useful hit | OOS |

Miss path reuses `out_of_scope_refusal` (educational SEBI/AMFI link) — no invented facts.

---

## 7. Parent expand (small-to-big)

```mermaid
sequenceDiagram
    participant R as Hybrid retriever
    participant C as Top children
    participant P as parents.json
    participant G as Generator

    R->>C: top-k children (k≤5)
    C->>C: dedupe by parent_id (preserve best child score)
    C->>P: load parents
    P->>G: parent texts (≤1500 tokens total)
    Note over G: Citation URL from winning child only
```

| Rule | Value |
|------|-------|
| Input | Fused children ordered by RRF |
| Dedupe | First (highest score) child per `parent_id` |
| Context budget | ≤ **1500** tokens across parents |
| Order in prompt | Higher RRF first |
| Citation winner | Child with highest RRF among those used (or first after scheme/topic match) |
| Number support-check | Child text first, then its parent |

Parents are **never** embedded or BM25-scored at query time.

---

## 8. Citation selection

| Rule | Detail |
|------|--------|
| Count | Exactly **one** `Citation` |
| Source | Winning child’s `source_url` + short label |
| Tie-break | Higher `source_trust` (`sebi` > `amfi` > `amc` > `seed_groww`) |
| Forbidden | Model-invented URLs; aggregating multiple sources |

`last_updated` footer = winning child’s `last_updated` (or registry `facts_as_of` if unknown).

---

## 9. Index I/O (runtime)

Read-only from active store (no staging at query time):

```text
data/index/active/
  children.json       # metadata + text
  parents.json        # parent_id → text
  bm25.json
  dense_vectors.json  # or companion TF-IDF if neural empty
  meta.json           # must match embed_query
```

Load once per process (or TTL cache); `GET /health` already surfaces `index: ready|missing`.

---

## 10. Config defaults

Align with `Settings` + chunkingstrategy §13:

```yaml
retrieval:
  hybrid: true
  rrf_k: 60
  child_top_k: 5
  dense_candidate_n: 50
  bm25_candidate_n: 50
  max_parent_tokens_context: 1500
  soft_topic_retry: true
  exclude_performance_on_factual: true
```

Env already present: `retrieval_child_top_k`, `retrieval_rrf_k` in `app/config.py`.

---

## 11. Implementation map (Phase 3)

| Piece | Location |
|-------|----------|
| Strategy (this doc) | `docs/retrievalstrategy.md` |
| Gate entry | `app/guards/pipeline.gate_message` |
| Scheme detect (shared) | `app/guards/refusal.detect_scheme_id` → move/share under `app/rag/detect.py` |
| Topic detect | `app/rag/detect.py` |
| RRF + hybrid | Promote `ingest/retrieve_smoke.py` → `app/rag/retrieve.py` |
| Index load | `app/rag/index.py` (read active) |
| Parent expand | `app/rag/expand.py` |
| `ask()` orchestrator | `app/rag/pipeline.py` |
| API | Extend beyond `/gate` → e.g. `POST /ask` (threads in Phase 4) |
| Golden tests | `tests/test_phase3_retrieval.py` + fixtures |

### Suggested `ask()` order

```text
gate = gate_message(text)
if gate.blocked: return gate.response
assert gate.intent == FACTUAL
scheme, topic = detect(text)
hits = hybrid_search(..., scheme_id=scheme, topic=topic, query_vector=embed_query(...))
if not hits: return out_of_scope_refusal(...)
parents = expand(hits)
draft = generate(parents, child_winner=hits[0])
return format(draft, citation=hits[0], disclaimer=...)
```

---

## 12. Quality gates (retrieval-specific)

| Gate | Target | When |
|------|--------|------|
| Phase 1 smoke still green | 10/10 expense+exit × schemes | Every ingest + CI |
| Golden FACTUAL top-1 scheme | ≥ 0.95 when scheme in query | Phase 3 / 6 |
| Keyword path | `exit load`, `TER`, `SIP` hit via BM25 (not dense-only) | Phase 3 exit |
| Empty / wrong AMC | OOS + educational link | Phase 3 exit |
| No performance children in FACTUAL hits | 100% | Unit assert |
| Query model == `meta.embedding_model` | Always | Runtime assert |

Phase 6: Precision@5 ≥ 0.80 (chunkingstrategy §11).

---

## 13. Anti-patterns (avoid)

- Running retrieval before Phase 2 gate  
- Embedding or searching **parents**  
- Dense-only search (dropping BM25)  
- Query embedding with a **different** model than active meta  
- Hard topic filter with no soft retry (brittle on “TER” vs `expense_ratio` wording)  
- Citing parent URL or inventing URLs  
- Returning returns/CAGR from indexed performance children on FACTUAL  
- Passing raw PII into embed/retrieve logs (gate already redacts)

---

## 14. Rollout

1. **Now (docs):** This strategy locks Phase 3 retrieval design against live index + embeddings.  
2. **Phase 3 implement:** detect → hybrid module → expand → `ask()` → golden tests; mark plan exit criteria.  
3. **Embed upgrade (optional, anytime):** set API key → re-ingest → denser paraphrase; keep hybrid+filters.  
4. **Phase 6:** Calibrate cosine / RRF floors; measure Precision@5 and scheme accuracy@1.

---

## Document map

| Doc | Role |
|-----|------|
| [`chunkingstrategy.md`](./chunkingstrategy.md) | What children/parents exist |
| [`embeddingstrategy.md`](./embeddingstrategy.md) | How children are vectorized |
| [`retrievalstrategy.md`](./retrievalstrategy.md) | How queries find and expand those children (**this file**) |
| [`architecture.md`](./architecture.md) | End-to-end flow |
| [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) | Phase 2 = gate; **Phase 3 = implement this** |
