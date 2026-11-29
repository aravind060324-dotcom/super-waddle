# Architecture: Mutual Fund FAQ Assistant

This document defines the end-to-end application architecture and flows for the facts-only mutual fund FAQ assistant described in [`problemstatement.md`](./problemstatement.md).

---

## 1. System Overview

A lightweight **RAG** stack: curated official corpus → embeddings + vector index → query pipeline (classify → retrieve → generate → cite) → minimal multi-thread chat UI.

```mermaid
flowchart TB
    subgraph Users
        U1[Retail Investor]
        U2[Support / Content Team]
    end

    subgraph Presentation["Presentation Layer"]
        UI[Minimal Chat UI]
        Threads[Multi-Thread Session Manager]
        Disc[Disclaimer Banner<br/>Facts-only. No investment advice.]
    end

    subgraph Application["Application Layer"]
        API[Chat / Thread API]
        Guard[Privacy & PII Guard]
        Intent[Intent Classifier]
        Refuse[Refusal Handler]
        RAG[RAG Orchestrator]
        Format[Response Formatter]
    end

    subgraph Retrieval["Retrieval Layer"]
        EmbedQ[Query Embedder]
        Detect[Scheme / topic detector]
        Filter[Metadata filters]
        VS[(Dense vector index)]
        BM25[(BM25 keyword index)]
        RRF[Hybrid RRF fusion]
        Parent[Parent expand]
        Cite[Citation Selector — child URL]
    end

    subgraph Generation["Generation Layer"]
        LLM[LLM — Facts-Only Prompt]
        Post[Post-checks<br/>≤3 sentences · 1 citation · footer]
    end

    subgraph Data["Data Layer"]
        Corpus[(Curated Corpus<br/>HDFC schemes)]
        Meta[(Source Metadata<br/>URL · last_updated)]
        Official[Official Sources<br/>AMC · AMFI · SEBI]
    end

    U1 & U2 --> UI
    UI --> Disc
    UI <--> Threads
    Threads <--> API
    API --> Guard --> Intent
    Intent -->|advisory / out-of-scope| Refuse
    Intent -->|factual| RAG
    RAG --> Detect --> Filter
    Filter --> EmbedQ --> VS
    Filter --> BM25
    VS --> RRF
    BM25 --> RRF
    RRF --> Parent --> Cite
    Cite --> LLM --> Post --> Format
    Refuse --> Format
    Format --> API --> UI
    Official -->|ingest| Corpus
    Corpus --> Meta
    Corpus -->|index| VS
```

---

## 2. Component Responsibilities

| Layer | Component | Responsibility |
|-------|-----------|----------------|
| UI | Chat interface | Welcome message, 3 example questions, disclaimer, thread list |
| UI | Thread manager | Isolated conversation history per thread |
| App | Privacy guard | Block PAN, Aadhaar, account numbers, OTP, email, phone |
| App | Intent classifier | Route factual vs advisory vs performance vs out-of-scope |
| App | Refusal handler | Polite refusal + educational AMFI/SEBI link |
| App | RAG orchestrator | Embed → retrieve → generate → format |
| Retrieval | Hybrid index | Dense + BM25 over **child** chunks; RRF fusion |
| Retrieval | Metadata filters | Constrain by `scheme_id` / `topic` / trust / non-performance |
| Retrieval | Parent expand | Small-to-big: match children, generate from parents |
| Retrieval | Citation selector | Pick **exactly one** source URL from winning **child** |
| Generation | Groq LLM (OpenAI-compatible chat) + post-checks | ≤3 sentences; no advice; append last-updated footer; extractive fallback if no key |
| Data | Corpus | HDFC scheme facts from official / seed Groww pages + AMC/AMFI/SEBI |

---

## 3. Corpus & Indexing Pipeline

Offline (or scheduled) pipeline that builds the searchable knowledge base.

```mermaid
flowchart LR
    subgraph Sources["Allowed Sources"]
        Groww[Groww seed scheme pages<br/>5 HDFC funds]
        AMC[HDFC AMC official pages / factsheets]
        AMFI[AMFI public data]
        SEBI[SEBI educational resources]
    end

    subgraph Ingest["Ingestion"]
        Fetch[Fetch / scrape allowed URLs]
        Clean[Clean & normalize text]
        Split[Heading / table / label split]
        PC[Parent 400–800 tok<br/>Child 80–256 tok]
        Enrich[Metadata + stable chunk_id]
        Val[Coverage & schema validation]
    end

    subgraph Index["Indexing"]
        Emb[Embed children]
        KW[BM25 index children]
        Stage[Staging collection]
        Swap[Atomic swap if valid]
    end

    Groww & AMC & AMFI & SEBI --> Fetch
    Fetch --> Clean --> Split --> PC --> Enrich --> Val
    Val --> Emb --> Stage
    Val --> KW --> Stage
    Stage --> Swap
```

**Full chunking rules:** see [`chunkingstrategy.md`](./chunkingstrategy.md) (size limits, overlap, parent–child, upsert, hybrid retrieval, quality metrics).

### Seed schemes (Groww reference context)

| Scheme | Seed URL |
|--------|----------|
| HDFC Mid Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |
| HDFC Small Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth |
| HDFC Large Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| HDFC Silver ETF FoF – Direct Growth | https://groww.in/mutual-funds/hdfc-silver-etf-fof-direct-growth |
| HDFC Multi Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth |

**Rule:** Answers cite official AMC / AMFI / SEBI (or document-backed) links—not blogs or unverified aggregators as authority.

### Chunk topic examples

- Expense ratio  
- Exit load  
- Minimum SIP / lump sum  
- ELSS lock-in  
- Riskometer  
- Benchmark index  
- Statement / capital gains download process  

### Chunking & retrieval defaults (summary)

| Concern | Decision |
|---------|----------|
| Strategy | Scheme × topic children; heading/table-first split (not sliding window) |
| Child size | 80–256 tokens (hard max 320) |
| Parent size | 400–800 tokens (hard max 1024) |
| Overlap | 0 between topics; 32–64 tokens only on forced splits |
| Identity | Stable `chunk_id` upsert; staging → atomic swap |
| Retrieve | Hybrid BM25 + dense (RRF), then parent expand |
| Filters | `scheme_id`, `topic`, exclude performance-only on FACTUAL |
| Quality | Coverage, Precision@5 ≥ 0.80, scheme accuracy@1 ≥ 0.95 |

---

## 4. End-to-End Query Flow

Primary runtime path from user message to displayed answer.

```mermaid
flowchart TD
    Start([User sends message in a thread]) --> PII{Contains PII?<br/>PAN / Aadhaar / account / OTP / email / phone}

    PII -->|Yes| PII_Refuse[Refuse: do not collect or process PII]
    PII -->|No| Classify{Intent classification}

    Classify -->|Advisory<br/>Should I invest? / Which is better?| Adv[Refusal Handler]
    Classify -->|Performance / returns / comparison| Perf[Link-only path:<br/>official factsheet URL]
    Classify -->|Out of corpus / unknown scheme| OOS[Polite out-of-scope + educational link]
    Classify -->|Factual FAQ| Retrieve

    Adv --> Edu[Attach AMFI / SEBI educational link]
    Perf --> Factsheet[Single factsheet citation]
    OOS --> Edu

    Retrieve[Embed query → top-k retrieve] --> Hit{Relevant chunks?}
    Hit -->|No| OOS
    Hit -->|Yes| Gen[LLM generate from retrieved context only]

    Gen --> Checks{Post-checks}
    Checks -->|Fails length / multi-cite / advice tone| Repair[Trim / regenerate / strip advice]
    Repair --> Checks
    Checks -->|Pass| Ok[Format final answer]

    PII_Refuse --> Ok
    Edu --> Ok
    Factsheet --> Ok

    Ok --> Out[Response:<br/>≤3 sentences<br/>exactly 1 citation<br/>Last updated from sources: date]
    Out --> UI([Render in active thread])
```

---

## 5. Intent Classification Detail

```mermaid
flowchart TD
    Q[User query] --> C{Classifier}

    C -->|investment advice / recommendation / which fund| ADV[ADVISORY → refuse]
    C -->|returns / CAGR / compare performance| PERF[PERFORMANCE → factsheet link only]
    C -->|expense ratio / exit load / SIP / lock-in / riskometer / benchmark / statements| FACT[FACTUAL → RAG]
    C -->|PII present| PII[PII → hard refuse]
    C -->|other AMC / non-MF / gibberish| OOS[OUT_OF_SCOPE → refuse + educate]
```

### Example mappings

| User asks | Intent | System action |
|-----------|--------|---------------|
| What is the expense ratio of HDFC Large Cap? | FACTUAL | RAG + cite |
| Minimum SIP for HDFC Mid Cap? | FACTUAL | RAG + cite |
| Should I invest in this fund? | ADVISORY | Refuse + AMFI/SEBI link |
| Which fund is better? | ADVISORY | Refuse + AMFI/SEBI link |
| What were 5-year returns? | PERFORMANCE | Official factsheet link only |
| My PAN is … | PII | Hard refuse; no storage |

---

## 6. RAG Orchestration Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Chat UI
    participant API as Chat API
    participant Guard as PII Guard
    participant Intent as Intent Classifier
    participant Det as Scheme/Topic detect
    participant Hyb as Hybrid RRF
    participant Par as Parent store
    participant LLM as LLM
    participant Fmt as Formatter

    User->>UI: Ask factual question (thread T)
    UI->>API: POST /threads/{T}/messages
    API->>Guard: Scan for PII
    Guard-->>API: Clean
    API->>Intent: Classify
    Intent-->>API: FACTUAL

    API->>Det: Detect scheme_id + topic
    Det->>Hyb: Filtered dense + BM25 → RRF
    Hyb-->>API: Top child hits + child citation URL
    API->>Par: Expand parent_ids
    Par-->>API: Parent context texts
    API->>LLM: Prompt(parent context, facts-only rules)
    LLM-->>API: Draft answer
    API->>Fmt: Enforce ≤3 sentences, 1 child citation, footer
    Fmt-->>API: Final payload
    API-->>UI: Answer + citation + last_updated
    UI-->>User: Render in thread T
```

### Facts-only generation contract

1. Use **only** retrieved context; do not invent numbers.  
2. No recommendations, opinions, or “better/worse” language.  
3. Max **3** sentences.  
4. Exactly **one** `source_url`.  
5. Footer: `Last updated from sources: <date>` from chunk metadata.  

---

## 7. Refusal & Special Paths

```mermaid
flowchart LR
    subgraph Advisory
        A1[Detect advisory language] --> A2[Polite refusal]
        A2 --> A3[Reinforce facts-only policy]
        A3 --> A4[Educational link AMFI / SEBI]
    end

    subgraph Performance
        P1[Detect returns / comparison] --> P2[Do not compute returns]
        P2 --> P3[Single official factsheet link]
        P3 --> P4[Footer with last_updated if available]
    end

    subgraph Privacy
        S1[Detect PII patterns] --> S2[Refuse immediately]
        S2 --> S3[Do not log raw PII]
    end
```

---

## 8. Multi-Thread Chat Flow

Supports multiple independent conversations simultaneously (per deliverable).

```mermaid
flowchart TD
    App([App load]) --> Welcome[Show welcome + disclaimer + 3 example questions]
    Welcome --> List[Thread list / New chat]

    List -->|New thread| Create[Create thread_id + empty history]
    List -->|Select thread| Load[Load thread history]

    Create --> Active[Active thread context]
    Load --> Active

    Active --> Msg[User message]
    Msg --> Pipeline[Query pipeline §4]
    Pipeline --> Append[Append user + assistant turns to thread_id only]
    Append --> Active

    Active -->|Switch thread| List
```

### Isolation rules

- History, retrieval context, and citations are scoped to `thread_id`.  
- Switching threads never mixes messages.  
- No cross-thread memory for RAG grounding (unless explicitly designed later).  

---

## 9. UI Flow (Minimal)

```mermaid
flowchart TD
    Load([Open app]) --> Banner[Visible disclaimer:<br/>Facts-only. No investment advice.]
    Banner --> Hero[Welcome message]
    Hero --> Examples[Three example questions]
    Examples --> Input[Chat input + thread sidebar]

    Examples -->|Click example| Prefill[Prefill / send example query]
    Prefill --> Pipeline[Query pipeline]
    Input -->|Send| Pipeline
    Pipeline --> Bubble[Assistant bubble:<br/>answer · citation · last updated]
```

### UI checklist

- [ ] Welcome message  
- [ ] Three example questions  
- [ ] Persistent disclaimer: “Facts-only. No investment advice.”  
- [ ] Thread create / switch / continue  

---

## 10. Privacy & Security Flow

```mermaid
flowchart TD
    In[Incoming message + any logs] --> Scan{Regex / detector:<br/>PAN · Aadhaar · account · OTP · email · phone}
    Scan -->|Match| Block[Block processing]
    Block --> NoStore[Do not persist raw value]
    NoStore --> SafeMsg[Generic privacy refusal to user]
    Scan -->|No match| Continue[Continue to intent / RAG]
```

**Hard rule:** Never collect, store, or process PAN, Aadhaar, account numbers, OTPs, emails, or phone numbers.

---

## 11. Response Lifecycle (Data Shape)

```mermaid
flowchart LR
    Raw[LLM draft] --> Norm[Normalize whitespace]
    Norm --> Sent[Cap at 3 sentences]
    Sent --> Cite[Attach exactly one source_url]
    Cite --> Foot[Append Last updated from sources: date]
    Foot --> Payload[API JSON → UI]
```

### Suggested response payload

```json
{
  "thread_id": "uuid",
  "type": "answer | refusal | performance_link | privacy_refusal",
  "text": "… ≤ 3 sentences …",
  "citation": {
    "url": "https://…",
    "label": "Official source"
  },
  "last_updated": "YYYY-MM-DD",
  "disclaimer": "Facts-only. No investment advice."
}
```

---

## 12. Deployment Topology (Logical)

```mermaid
flowchart TB
    subgraph Client
        Browser[Browser SPA / simple web UI]
    end

    subgraph Backend
        Srv[API server]
        Worker[Optional ingest / reindex job]
    end

    subgraph Stores
        VDB[(Vector DB / local index)]
        Files[(Corpus files + metadata)]
        ThreadsDB[(Thread message store<br/>no PII)]
    end

    Browser --> Srv
    Srv --> VDB
    Srv --> ThreadsDB
    Worker --> Files --> VDB
```

---

## 13. Success Mapping (Architecture → Criteria)

| Success criterion | Architectural control |
|-------------------|----------------------|
| Accurate factual retrieval | Curated corpus + RAG over official chunks |
| Facts-only responses | Intent gate + prompt contract + post-checks |
| Valid source citations | Citation selector enforces exactly one URL |
| Refuse advisory queries | Dedicated refusal path + educational link |
| Clean minimal UI | Welcome, examples, disclaimer, threads |

---

## 14. Known Architectural Limits

- Corpus limited to selected **HDFC** schemes (and allowed official docs).  
- Groww URLs are **seed / reference** context; authoritative citations prefer AMC / AMFI / SEBI.  
- No live portfolio, KYC, or account actions.  
- No computed returns or peer comparisons.  
- Answer quality depends on corpus freshness (`last_updated`).  

---

## Summary

The application is a **compliance-first RAG FAQ**: ingest official HDFC-related facts → index → classify every query → retrieve or refuse → generate short cited answers → render in a **single-session** UI (no server-side multi-thread store; Phase 4 skipped) with a permanent facts-only disclaimer.

**Handoff docs:** root [`README.md`](../README.md) · [`runbook.md`](./runbook.md) · [`demo-script.md`](./demo-script.md) · [`known-limitations.md`](./known-limitations.md) · [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md).
