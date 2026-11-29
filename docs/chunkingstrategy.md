# Chunking & Retrieval Strategy

Canonical spec for efficient corpus build and retrieval.  
Implements gaps called out against [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) and [`architecture.md`](./architecture.md).

---

## 1. Goals

| Goal | How chunking helps |
|------|--------------------|
| Accurate facts | One atomic fact unit per `(scheme_id, topic)` |
| No invented numbers | Small chunks → easy support-check against context |
| Exactly one citation | Child chunk carries a single `source_url` |
| Fast ingest / re-ingest | Stable `chunk_id` upsert; no duplicate vectors |
| Precise retrieval | Hybrid (BM25 + dense) + metadata filters |

---

## 2. Chunk Size & Token Limits

| Parameter | Value | Notes |
|-----------|-------|--------|
| **Child (index) chunk** | **80–256 tokens** target; hard max **320** | Fits one FAQ fact + short surrounding sentence |
| **Parent (context) chunk** | **400–800 tokens**; hard max **1024** | Section-level context for LLM generation |
| **Min child size** | **40 tokens** | Below this, merge with sibling under same topic or drop |
| **Embed batch** | Model max input; truncate children at 320 | Never embed truncated mid-number without validation |

**Rule:** Prefer many small topic children over one large page blob. Factsheets must not be indexed as a single multi-thousand-token chunk.

```mermaid
flowchart LR
    Doc[Clean document] --> Sections[Split by heading / table]
    Sections --> Parent[Parent chunk 400–800 tok]
    Parent --> Children[Topic children 80–256 tok]
    Children --> Index[(Dense + BM25 index)]
    Parent --> Store[(Parent store by parent_id)]
```

---

## 3. Overlap & Boundary Rules

| Rule | Spec |
|------|------|
| **Default overlap** | **0** between topic children (topics are discrete) |
| **Forced split overlap** | If a topic block &gt; 320 tokens, split with **32–64 token overlap** on sentence boundaries |
| **Never split inside** | Currency amounts, `%`, dates, `scheme_id`, table rows, hyphenated load schedules |
| **Sentence boundary** | Split only at `.` `?` `!` followed by space/newline — not inside abbreviations (`e.g.`, `SEBI.`, `Ltd.`) |
| **Table boundary** | Keep a full table row atomic; if table is huge, keep header row + relevant rows only for that topic |
| **Boilerplate** | Strip nav, disclaimers-as-footer noise, cookie banners before chunking (keep product disclaimer in UI, not in every chunk) |

---

## 4. Split Algorithm (Priority Order)

Do **not** default to fixed sliding windows. Apply in order:

```mermaid
flowchart TD
    T[Clean text for one scheme doc] --> H{Has clear headings / labels?}
    H -->|Yes| Head[Split on headings / FAQ labels<br/>Expense Ratio, Exit Load, SIP, …]
    H -->|No| Lab[Label-assisted extract<br/>regex/keyword windows around topic terms]
    Head --> Top{Maps to known topic?}
    Lab --> Top
    Top -->|Yes| TopicChild[Emit topic child + attach parent]
    Top -->|No / leftover| Sem[Semantic or sentence pack<br/>only if &lt; 256 tok and non-performance]
    Sem --> Drop{Performance / returns table?}
    Drop -->|Yes| PerfMeta[Store as PERFORMANCE metadata only<br/>do not use for factual RAG answers]
    Drop -->|No| Other[doc_type=general; low priority retrieve]
    TopicChild --> Size{Size within limits?}
    Size -->|Too big| Resplit[Sentence-split + 32–64 overlap]
    Size -->|Too small| Merge[Merge same-topic siblings]
    Size -->|OK| ID[Assign chunk_id + metadata]
    Resplit --> ID
    Merge --> ID
```

### 4.1 Heading / label split (primary)

Match section titles or bold labels to canonical topics:

| Canonical `topic` | Label cues (examples) |
|-------------------|------------------------|
| `expense_ratio` | Expense ratio, TER, Total Expense Ratio |
| `exit_load` | Exit load, redemption load |
| `min_sip` | Minimum SIP, SIP amount, min investment |
| `min_lump_sum` | Minimum lump sum, min purchase |
| `elss_lock_in` | Lock-in, ELSS (only if scheme is ELSS) |
| `riskometer` | Riskometer, risk level, product risk |
| `benchmark` | Benchmark, benchmark index |
| `statements_process` | Account statement, capital gains, download statement |

### 4.2 Table-aware split

- Detect markdown/HTML/PDF tables.
- Map columns to topics when possible (e.g. row “Exit Load” → `exit_load`).
- Serialize row as plain text: `Exit Load: 1% if redeemed within 1 year`.
- Do **not** flatten entire multi-topic tables into one child.

### 4.3 Fixed window (last resort only)

- Window **200 tokens**, stride **150** (50-token overlap) **only** for unstructured narrative with no labels.
- Tag `split_method: window` for audit; prefer re-labeling later.

---

## 5. Parent–Child (Small-to-Big) Retrieval

| Layer | Stored? | Role |
|-------|---------|------|
| **Child** | Vector + BM25 index | Matching / ranking |
| **Parent** | Key-value / doc store by `parent_id` | LLM context expansion |

**Runtime:**

1. Retrieve top-k **children** (hybrid + filters).  
2. Dedupe by `parent_id`.  
3. Load **parents** for generation (cap total parent tokens ≤ ~1500).  
4. **Citation** always from the winning **child**’s `source_url` (exactly one).  
5. Number support-check runs against child text first, then parent if needed.

```mermaid
sequenceDiagram
    participant Q as Query
    participant H as Hybrid retriever
    participant C as Child hits
    participant P as Parent store
    participant L as LLM

    Q->>H: embed + BM25
    H->>C: top-k children
    C->>P: fetch parents by parent_id
    P->>L: parent texts as context
    Note over L: Cite child.source_url only
```

---

## 6. Chunk Identity, Dedup & Upsert

### 6.1 Stable `chunk_id`

```text
chunk_id = hash(
  scheme_id + "|" + topic + "|" + source_url + "|" + normalize(text_fingerprint)
)
```

- `text_fingerprint` = whitespace-normalized first 200 chars + length (or content hash of full child text).  
- `parent_id` = hash(`scheme_id + "|" + source_url + "|" + section_anchor`).

### 6.2 Canonical topic rule

- At most **one active child** per `(scheme_id, topic)` for authoritative answers.  
- If Groww + AMC both exist → **keep AMC** (or AMFI/SEBI); demote/delete Groww child for that topic.  
- Trust rank for retention: `sebi` ≥ `amfi` ≥ `amc` ≥ `seed_groww`.

### 6.3 Ingest upsert

| Step | Action |
|------|--------|
| 1 | Build new chunk set in a **staging** collection |
| 2 | Upsert by `chunk_id` (replace text/embeddings/metadata) |
| 3 | Delete index IDs present in old active set but missing in new set (for that scheme or full rebuild) |
| 4 | **Atomic swap** staging → active only if validation passes |
| 5 | On embed failure → **abort swap**; keep previous active index |

Never append-only re-ingest without dedup (prevents duplicate vectors).

---

## 7. Metadata Schema (Required)

```json
{
  "chunk_id": "sha256…",
  "parent_id": "sha256…",
  "scheme_id": "hdfc_large_cap_direct_growth",
  "scheme_aliases": ["hdfc large cap", "large cap direct growth"],
  "topic": "expense_ratio",
  "text": "…",
  "source_url": "https://…",
  "source_trust": "amc",
  "last_updated": "YYYY-MM-DD",
  "doc_type": "factsheet | scheme_page | amfi | sebi | seed",
  "split_method": "heading | table | label | window",
  "token_count": 128,
  "is_performance_only": false
}
```

Validation at ingest: reject if any of `chunk_id`, `scheme_id`, `topic`, `text`, `source_url`, `last_updated` missing (use `unknown` only for date when document date absent).

---

## 8. Hybrid Retrieval (BM25 + Dense)

| Channel | Strength | Use |
|---------|----------|-----|
| **Dense embeddings** | Paraphrase (“what’s the TER?”) | Semantic FAQ match |
| **BM25 / keyword** | Exact terms (`exit load`, `SIP`, `riskometer`) | Precise label hit |

**Fusion (default):** Reciprocal Rank Fusion (RRF)

\[
score(d) = \sum_{r \in \{dense, bm25\}} \frac{1}{k + rank_r(d)}
\]

with \(k = 60\), then take top-k (default **k = 5** children before parent expand).

**Weights (optional tuning):** start equal; if keyword topics underperform, boost BM25 rank weight.

**Do not** retrieve `is_performance_only: true` children on `FACTUAL` path.

---

## 9. Metadata Filters at Retrieve Time

Apply **before** or **as constrained search**:

| Signal in query | Filter |
|-----------------|--------|
| Scheme name / alias detected | `scheme_id == detected` |
| Topic cue detected | `topic == mapped_topic` (soft: boost if filter empty) |
| FACTUAL intent | `is_performance_only == false` |
| Trust preference | Prefer higher `source_trust`; filter out `seed` if `amc` exists for same topic |

```mermaid
flowchart TD
    Q[Query] --> Detect[Detect scheme_id + topic cues]
    Detect --> F[Metadata pre-filter]
    F --> Dense[Dense top-n]
    F --> BM25[BM25 top-n]
    Dense --> RRF[RRF fusion]
    BM25 --> RRF
    RRF --> Thr{Score ≥ threshold?}
    Thr -->|No| OOS[OUT_OF_SCOPE]
    Thr -->|Yes| Parent[Load parents → generate]
```

**Wrong-scheme guard:** If top child `scheme_id` ≠ detected scheme, drop or re-query with hard filter (see edge case E3.4).

---

## 10. Similarity / Acceptance Thresholds

| Check | Default | On fail |
|-------|---------|---------|
| Dense cosine / distance floor | Configure per embedding model; start conservative | Exclude hit |
| RRF / fused top-1 relative gap | If top-1 weak vs empty corpus baseline | OOS |
| Topic mismatch after filter | No child with requested topic | OOS or clarify |
| Number in answer ⊆ child/parent text | Support check | Repair or OOS |

Exact numeric thresholds are calibrated in Phase 6 against the golden set; document final values in README.

---

## 11. Chunk Quality Evaluation Metrics

Run after every ingest and in Phase 6 CI.

| Metric | Target | How |
|--------|--------|-----|
| **Coverage** | ≥ 1 child for each (scheme × required topic) where data exists | Inventory report |
| **Precision@5** (golden queries) | ≥ **0.80** relevant children | Labeled golden set |
| **Scheme accuracy@1** | ≥ **0.95** top child correct scheme | Golden with scheme in query |
| **Topic accuracy@1** | ≥ **0.90** | Golden topic labels |
| **Dup rate** | **0** duplicate `chunk_id`; ≤ 1 active per (scheme, topic) authoritative | Index audit |
| **Metadata completeness** | **100%** required fields | Schema validator |
| **Orphan parents** | **0** children with missing parent | Join check |
| **Avg child tokens** | Within 80–256 band for ≥ **90%** children | Stats |
| **Answer support rate** | ≥ **0.95** golden answers’ numbers found in context | Phase 3 integration |

**Smoke set (minimum):** one query per scheme for `expense_ratio` and `exit_load` (10 queries) before accepting an index swap.

---

## 12. Implementation Checklist (Build Order)

- [x] Topic taxonomy + alias map (schemes + labels) — `config_chunking.py`  
- [x] Cleaner + heading/table splitter — `splitter.py` + researched `data/corpus/raw/*.md`  
- [x] Parent/child emitter + size/overlap enforcement  
- [x] `chunk_id` / upsert / staging swap  
- [x] Trust-rank demotion of seed when AMC exists  
- [x] Dense index + BM25 index on child text (local TF-IDF + BM25)  
- [x] Query-time scheme/topic filters in smoke hybrid search  
- [x] RRF fusion (+ parent store for expand in Phase 3)  
- [x] Ingest validation report + 10-query smoke (Precision@5 golden set expands in Phase 6)  

---

## 13. Config Defaults (Suggested)

```yaml
chunking:
  child_tokens_target_min: 80
  child_tokens_target_max: 256
  child_tokens_hard_max: 320
  parent_tokens_target_max: 800
  parent_tokens_hard_max: 1024
  overlap_tokens_on_forced_split: 48
  window_fallback_size: 200
  window_fallback_stride: 150

retrieval:
  hybrid: true
  rrf_k: 60
  child_top_k: 5
  max_parent_tokens_context: 1500
  factual_exclude_performance_only: true
  prefer_trust_order: [sebi, amfi, amc, seed_groww]

ingest:
  staging_swap: true
  fail_on_metadata_incomplete: true
  fail_on_coverage_drop: true
```

---

## Document Map

| Doc | Role |
|-----|------|
| [`chunkingstrategy.md`](./chunkingstrategy.md) | Chunk size, split, parent–child, hybrid, metrics (this file) |
| [`embeddingstrategy.md`](./embeddingstrategy.md) | Embed children with `text-embedding-3-small` (+ TF-IDF fallback) |
| [`retrievalstrategy.md`](./retrievalstrategy.md) | Query-time detect → filter → RRF → parent expand (Phase 3) |
| [`architecture.md`](./architecture.md) | System flows; references this strategy |
| [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md) | Phase tasks that implement this strategy |
| [`edgecases.md`](./edgecases.md) | Failure modes (topic bleed, dups, wrong scheme) |
