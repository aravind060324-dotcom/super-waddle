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

## Flagship expansion (2026-11-30)

Added one Direct Growth flagship for each Groww AMC listing in the updated problem statement,
keeping the original five HDFC schemes. Facts curated primarily from Groww Direct Growth pages
(`source_trust: seed_groww`) with AMC landing URLs for citations/performance links.

### Flagship swaps vs plan defaults

- **Carnelian Mutual Fund**: Default Carnelian Shift Strategy is a PMS, not an MF; used Carnelian Small Cap Fund Direct Growth instead.
- **Choice Mutual Fund**: No Choice Equity Fund on Groww; used Choice Large & Mid Cap Fund Direct Growth (flagship equity).
- **Aditya Birla Sun Life Mutual Fund**: Frontline Equity not listed as Direct Growth on Groww; used ABSL Flexi Cap Fund (legacy Birla Sun Life Equity Fund seed URL).
- **Canara Robeco Mutual Fund**: Bluechip Equity naming on Groww maps to Canara Robeco Large Cap Fund Direct Growth.

## Full AMC catalog expansion (2026-11-30)

Fetched Direct Growth schemes from Groww `fund_house` filter API for each AMC listing
in the problem statement. HDFC remains the five explicit scheme URLs only.

Counts:
- Carnelian Mutual Fund: 2
- Choice Mutual Fund: 4
- Bajaj Finserv Mutual Fund: 21
- Navi Mutual Fund: 17
- DSP Mutual Fund: 57
- Aditya Birla Sun Life Mutual Fund: 82
- UTI Mutual Fund: 66
- Canara Robeco Mutual Fund: 27
- WhiteOak Capital Mutual Fund: 22
- ITI Mutual Fund: 22
- HDFC (explicit schemes kept): 5
- Registry total: 325

Facts are primarily Groww seed (`source_trust: seed_groww`). Benchmark names are often
missing on the listing API and point readers to AMC SID/factsheet.
