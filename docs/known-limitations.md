# Known Limitations

Ship limitations for README / handoff (Phase 6 findings, finalized in Phase 7). Complements [`architecture.md`](./architecture.md) §14.  
Ops refresh: [`runbook.md`](./runbook.md). Demo coverage: [`demo-script.md`](./demo-script.md).

## Product scope

- Corpus covers **5 HDFC Direct Growth schemes** plus **full Direct Growth catalogs** for Carnelian, Choice, Bajaj Finserv, Navi, DSP, ABSL, UTI, Canara Robeco, WhiteOak, and ITI (Groww seed listings). Other AMCs / non-Direct / non-Growth plans are out of scope. Benchmark names are often missing on Groww and redirect to AMC SID/factsheet.
- Groww URLs are **seed / discovery** context; authoritative citations prefer AMC / AMFI / SEBI links when present in the index.
- **No** portfolio, KYC, account login, SIP calculators, or transaction actions.
- **No** computed returns, CAGR, peer “better/worse” rankings, or personalized suitability.

## Answer quality

- Factual answers depend on corpus freshness (`last_updated` on chunks). Stale AMC disclosures require a re-ingest (see README).
- When the chat LLM is not configured, answers use an **extractive offline generator** grounded in retrieved child/parent text.
- Hybrid retrieval (BM25 + dense RRF) can still miss poorly phrased queries; users should name the scheme and topic (e.g. “expense ratio”, “exit load”).
- At most **one citation** and **≤3 sentences** per response by design — not a full SID summary.

## Privacy & compliance

- PII (PAN, Aadhaar, account/folio numbers, OTP, email, phone) is **refused** and must not be stored; logs are redacted via a central filter. Detection is pattern-based and may have rare false positives/negatives.
- Advisory and performance queries are refused or link-only; edge phrasing may occasionally need classifier expansion (see `docs/edgecases.md`).

## Sessions & UI

- **Single-session** browser chat only (Phase 4 multi-thread API skipped). Reloading the page clears history; nothing is persisted server-side.
- Bottom/top nav items other than Scheme Q&A are placeholders and not implemented.

## Operational

- Dense embeddings may use a local hashing/TF-IDF fallback when `EMBEDDING_API_KEY` is unset; re-ingest with a production embedding model before production deploy if required.
- Index publish uses staging → atomic swap; a failed embed keeps the previous active index.
- Precision@5 / scheme@1 / topic@1 gates are enforced in Phase 6 tests against a fixed golden set — expand that set when adding schemes or topics.

## Open non-P0 items

None blocking ship as of Phase 7 close. Track polish items in [`edgecases.md`](./edgecases.md) (P1/P2).
