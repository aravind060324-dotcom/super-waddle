# Corpus fine-tune notes (Phase 1)

Collected: **2026-11-29** · Facts as-of NAV/pages: **2026-11-27**

## Fine-tuning applied

1. **AMC preferred for citations** — TER, SIP, riskometer, lock-in, exit load (where AMC page stated it) use `hdfcfund.com` Direct Plan URLs.
2. **Groww used as seed** — lumpsum mins and some exit/benchmark fields when AMC page omitted explicit Direct Plan wording; tagged `source_trust: seed_groww`.
3. **No returns in factual chunks** — performance tables stripped; `performance_factsheet` children marked `is_performance_only: true`.
4. **Silver exit load** — 15-day window (not 1 year), from AMC Direct page.
5. **Not ELSS** — all five schemes `elss_lock_in = NA`.
6. **Shared statements process** — one CAMS/official-portal instruction cloned per scheme as `statements_process`.
7. **Aliases** — midcap/multicap/silver naming variants in registry for retrieval filters.

## TER snapshot (Direct)

| Scheme | TER | Citation trust |
|--------|-----|----------------|
| Large Cap | 0.99% | AMC |
| Mid Cap | 0.73% | AMC |
| Small Cap | 0.79% | AMC |
| Multi Cap | 0.95% | AMC |
| Silver ETF FoF | 0.22% | AMC |

## Follow-ups

- Replace remaining `seed_groww` exit_load/benchmark rows with SID/factsheet PDF extracts when available.
- Wire OpenAI embeddings when `EMBEDDING_API_KEY` is set (currently local TF-IDF dense + BM25 hybrid).
