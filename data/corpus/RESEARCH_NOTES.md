# Data research notes (chunking input)

Research date: **2026-11-29**

## Method

1. Fetch Groww seed pages (reference discovery) for five HDFC Direct Growth schemes.  
2. Fetch **HDFC AMC Direct Plan** pages as authoritative citation sources.  
3. Capture structured markdown under `data/corpus/raw/*_amc.md` with topic headings for the splitter.  
4. Run heading → table → label → window chunking (`backend/app/ingest/splitter.py`).  
5. Trust-rank dedupe: `amc` wins over `seed_groww` for the same `(scheme_id, topic)`.

## Findings (Direct plan)

| Scheme | TER | Exit load | Min SIP | Lock-in | Risk | Benchmark |
|--------|-----|-----------|---------|---------|------|-----------|
| Large Cap | 0.99% | 1% / 1 year | ₹100 | NA | Very High | NIFTY 100 TRI |
| Mid Cap | 0.73% | 1% / 1 year | ₹100 | NA | Very High | NIFTY Midcap 150 TRI |
| Small Cap | 0.79% | 1% / 1 year | ₹100 | NA (not ELSS) | Very High | BSE 250 SmallCap TRI |
| Multi Cap | 0.95% | 1% / 1 year | ₹100 | NA | Very High | NIFTY500 MultiCap 50:25:25 TRI |
| Silver ETF FoF | 0.22% | 1% / **15 days** | ₹100 | NA | Very High | Domestic Price of Silver |

### Upgrades vs earlier seed-only fields

- **Mid Cap exit load + benchmark** now from AMC Direct page (not Groww-only).  
- **Small Cap exit load + benchmark + min investment FAQ** from AMC Direct page.  
- Silver exit load confirmed **15 days** (not 1 year).  
- Performance/returns sections tagged `is_performance_only` and excluded from FACTUAL retrieval.

## Official URLs (AMC)

- https://www.hdfcfund.com/explore/mutual-funds/hdfc-large-cap-fund/direct  
- https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct  
- https://www.hdfcfund.com/explore/mutual-funds/hdfc-small-cap-fund/direct  
- https://www.hdfcfund.com/explore/mutual-funds/hdfc-multi-cap-fund/direct  
- https://www.hdfcfund.com/explore/mutual-funds/hdfc-silver-etf-fund-fof/direct  

## Statements process

Shared research doc: `raw/_shared_statements_amfi.md` → CAMS / AMC / MF Central only; no PII collection.

## Chunking implementation map

| Strategy rule | Code |
|---------------|------|
| Heading/label map | `splitter.map_heading_to_topic` |
| Table row → topic | `splitter.extract_table_topic_rows` |
| Label window | `splitter.label_window_extract` |
| Window fallback | `sections_to_chunks` last resort |
| Forced split + overlap | `force_split_with_overlap` |
| Parent–child | `sections_to_chunks` / `_emit` |
| Trust dedupe | `chunker.dedupe_authoritative` |
