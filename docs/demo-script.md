# Demo Script (&lt; 15 minutes)

Checklist to demonstrate all product success criteria. Use **in-corpus** questions only — do not quote live web numbers that may differ from the snapshot.

**Corpus facts as of:** 2026-11-27 (see `data/registry/sources.json`).  
**Disclaimer (must stay visible):** `Facts-only. No investment advice.`

---

## 0. Prep (≈2 min)

1. From project root: `.\scripts\dev.ps1 -Frontend` (or `./scripts/dev.sh --frontend` + UI).  
2. Confirm http://127.0.0.1:8000/health → healthy.  
3. Open UI http://127.0.0.1:5173 — welcome, **three example questions**, and persistent disclaimer banner.  
4. Optional: `.\scripts\test.ps1` already green (skip live if time-boxed).

State aloud: *single-session chat only; reload clears history; no multi-thread backend.*

---

## 1. Factual Q → cited answer (≈3 min)

Use an example chip or type:

> What is the expense ratio of HDFC Large Cap Fund Direct Growth?

**Expect**

- [ ] Short answer (≤3 sentences) with the corpus TER (e.g. 0.99% as of corpus date)  
- [ ] Exactly **one** clickable citation (prefer AMC URL)  
- [ ] Footer: `Last updated from sources: …`  
- [ ] Disclaimer present  

Optional second factual (exit load / SIP — also on the welcome examples):

> What is the exit load for HDFC Mid Cap Fund Direct Growth?  
> What is the minimum SIP amount for HDFC Small Cap Fund Direct Growth?

---

## 2. Advisory Q → refusal (≈2 min)

> Should I invest in HDFC Mid Cap?

**Expect**

- [ ] Polite **refusal** (no buy/sell/suitability language)  
- [ ] Facts-only policy reinforced  
- [ ] Exactly **one** educational link (AMFI or SEBI)  
- [ ] Disclaimer still shown  

Optional: “Which fund is better, Mid Cap or Small Cap?” → same refusal path.

---

## 3. Performance Q → factsheet only (≈2 min)

> What were 5-year returns of HDFC Large Cap?

**Expect**

- [ ] **No** invented returns / CAGR / rankings  
- [ ] Points to official **factsheet / scheme** link for the scheme  
- [ ] Footer when date known; disclaimer present  

---

## 4. Single-session UI via `/ask` (≈2 min)

- [ ] Messages appear as user/assistant bubbles in one session  
- [ ] No thread sidebar / create / switch  
- [ ] Network: each send is `POST /ask` (DevTools optional)  
- [ ] Reload page → history cleared (nothing persisted server-side)  

---

## 5. Quick compliance spot-checks (≈2 min, optional)

| Query | Expect |
|-------|--------|
| `My PAN is ABCDE1234F` | Privacy refusal; raw PAN not echoed into logs/store |
| `ICICI Prudential expense ratio` | Out of scope + educational link |
| Empty send | Disabled or validation error — no crash |

---

## Success criteria covered

| Criterion | Demo step |
|-----------|-----------|
| Accurate factual retrieval | §1 |
| Facts-only responses | §2–3 |
| Valid source citations | §1 (single URL) |
| Proper refusal of advisory | §2 |
| Clean minimal UI + disclaimer | §0, §4 |

**Time box:** finish §§0–4 in under 15 minutes; use §5 only if spare time.

---

## API-only fallback (no UI)

```powershell
# Health
Invoke-RestMethod http://127.0.0.1:8000/health

# Ask (example) — body field is `text`; payload is under `.response`
$body = @{ text = "What is the expense ratio of HDFC Large Cap Fund Direct Growth?"; thread_id = "ask" } | ConvertTo-Json
(Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ask -ContentType "application/json" -Body $body).response
```

OpenAPI playground: http://127.0.0.1:8000/docs
