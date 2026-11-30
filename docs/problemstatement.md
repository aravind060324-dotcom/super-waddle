# Problem Statement: Mutual Fund FAQ Assistant (Facts-Only Q&A)

## Overview

Build a **facts-only FAQ assistant** for mutual fund schemes, using Groww as the reference product context. The assistant answers objective, verifiable queries by retrieving information exclusively from official public sources (AMC websites, AMFI, SEBI).

The system must **never** provide investment advice, opinions, or recommendations. Every response must include a single, clear source link and follow defined constraints for clarity, accuracy, and compliance.

## Objective

Design and implement a lightweight **Retrieval-Augmented Generation (RAG)** assistant that:

- Answers factual queries about mutual fund schemes
- Uses a curated corpus of official documents
- Provides concise, source-backed responses

## Target Users

- Retail investors comparing mutual fund schemes
- Customer support and content teams handling repetitive mutual fund queries

## Scope of Work

### 1. Corpus Definition

- Curate **one flagship Direct Growth scheme** per AMC listing below, plus the five HDFC scheme pages
- Groww URLs are seed / discovery; citations prefer AMC / AMFI / SEBI

**HDFC schemes (Groww scheme pages):**

| Scheme | Seed URL |
|--------|----------|
| HDFC Mid Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |
| HDFC Small Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth |
| HDFC Large Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| HDFC Silver ETF FoF – Direct Growth | https://groww.in/mutual-funds/hdfc-silver-etf-fof-direct-growth |
| HDFC Multi Cap Fund – Direct Growth | https://groww.in/mutual-funds/hdfc-multi-cap-fund-direct-growth |

**Additional AMC listings (one flagship Direct Growth each):**

| AMC (Groww listing) | Curated flagship |
|---------------------|------------------|
| Carnelian | Carnelian Small Cap Fund – Direct Growth |
| Choice | Choice Large & Mid Cap Fund – Direct Growth |
| Bajaj Finserv | Bajaj Finserv Flexi Cap Fund – Direct Growth |
| Navi | Navi Nifty 50 Index Fund – Direct Growth |
| DSP | DSP Mid Cap Fund – Direct Growth |
| Aditya Birla Sun Life | ABSL Flexi Cap Fund – Direct Growth |
| UTI | UTI Flexi Cap Fund – Direct Growth |
| Canara Robeco | Canara Robeco Large Cap Fund – Direct Growth |
| WhiteOak Capital | WhiteOak Capital Mid Cap Fund – Direct Growth |
| ITI | ITI Small Cap Fund – Direct Growth |

See `data/registry/sources.json` and `data/corpus/RESEARCH_NOTES.md` for seed/AMC URLs and flagship swaps.

### 2. FAQ Assistant Requirements

The assistant must answer **facts-only** queries such as:

- Expense ratio of a scheme
- Exit load details
- Minimum SIP amount
- ELSS lock-in period
- Riskometer classification
- Benchmark index
- Process to download statements or capital gains reports

**Response format (required):**

- Maximum of **3 sentences**
- Exactly **one** citation link
- Footer: `Last updated from sources: <date>`

### 3. Refusal Handling

Refuse non-factual or advisory queries, for example:

- “Should I invest in this fund?”
- “Which fund is better?”

Refusal responses should:

- Be polite and clearly worded
- Reinforce the facts-only limitation
- Provide a relevant educational link (e.g. AMFI or SEBI resource)

### 4. User Interface (Minimal)

Include a simple interface with:

- A welcome message
- Three example questions
- A visible disclaimer: **“Facts-only. No investment advice.”**

## Constraints

### Data and Sources

- Use only official public sources (AMC, AMFI, SEBI)
- Do **not** use third-party blogs or aggregator websites as authoritative sources for answers

### Privacy and Security

Do not collect, store, or process:

- PAN or Aadhaar numbers
- Account numbers
- OTPs
- Email addresses or phone numbers

### Content Restrictions

- No investment advice or recommendations
- No performance comparisons or return calculations
- For performance-related queries, provide a link to the official factsheet only

### Transparency

- Responses must be short, factual, and verifiable
- Every answer must include a source link and last-updated date

## Expected Deliverables

| Deliverable | Details |
|-------------|---------|
| **README** | Setup instructions, selected AMCs/schemes, architecture overview (RAG), known limitations — see root [`README.md`](../README.md) |
| **Disclaimer snippet** | “Facts-only. No investment advice.” |
| **Chat UI** | Single-session RAG FAQ via `POST /ask` (multi-thread backend **out of scope** — Phase 4 skipped; see [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md)) |
| **Runbook + demo** | [`runbook.md`](./runbook.md), [`demo-script.md`](./demo-script.md) |

## Success Criteria

- Accurate retrieval of factual mutual fund information
- Strict adherence to facts-only responses
- Consistent inclusion of valid source citations
- Proper refusal of advisory queries
- Clean, minimal, and user-friendly interface

## Summary

Build a trustworthy, transparent, and compliant mutual fund FAQ assistant that prioritizes **accuracy over intelligence**. Users should receive only verified, source-backed financial information—without advisory bias or speculative content.
