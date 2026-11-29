# Operations Runbook

How to refresh the index and extend the corpus for the Mutual Fund FAQ Assistant.  
Companion to the root [`README.md`](../README.md) and [`phasewiseimplementationplan.md`](./phasewiseimplementationplan.md).

**Disclaimer string (do not drift):** `Facts-only. No investment advice.`

---

## 1. Re-ingest / refresh `last_updated`

Use when AMC disclosures change (TER, exit load, SIP mins, riskometer, etc.) or after editing cleaned corpus JSON.

### Steps

1. **Backup habit (recommended)**  
   Copy `data/index/active/` to something like `data/index/backup-YYYYMMDD/` before a major refresh. Staging swap already keeps the previous active index if embed/validation **fails**, but a successful swap replaces active contents.

2. **Update sources of truth**  
   - Prefer official AMC / AMFI / SEBI text under `data/corpus/raw/` and facts in `data/corpus/cleaned/<scheme_id>.json`.  
   - Set `facts_as_of` (and per-fact disclosure dates in the fact `text`) to the disclosure date you verified.  
   - Update `data/registry/sources.json` → `facts_as_of` / `collected_at` when the whole corpus refresh lands.

3. **Optional template expand**  
   ```powershell
   python scripts\fine_tune_corpus.py
   ```

4. **Ingest** (from project root, venv active, `PYTHONPATH` includes `backend`):  
   ```powershell
   python scripts\ingest.py
   ```  
   Expect staging validation → **atomic swap** → smoke summary. On embed/validation failure, active index is unchanged.

5. **Confirm freshness**  
   - Check `data/index/active/coverage_report.json` and child `last_updated` fields.  
   - Ask a known factual question via UI or `POST /ask`; footer should show `Last updated from sources: <date>`.

6. **Regression**  
   ```powershell
   .\scripts\test.ps1
   ```

### Notes

- Failed embeds **do not** wipe the previous active index.  
- If you change `EMBEDDING_BACKEND` / `EMBEDDING_API_KEY` / model, **always re-ingest** so query embeddings match `data/index/active/meta.json`.  
- Treat answers as potentially stale when `last_updated` is older than your ops policy window (no hard API block).

---

## 2. Add a new scheme

Goal: registry → cleaned facts → aliases / intent → ingest → golden tests.

### Checklist

1. **Registry** — add an entry under `schemes` in [`data/registry/sources.json`](../data/registry/sources.json):  
   - `scheme_id` (snake_case, stable)  
   - `name`, `aliases` (include common short names)  
   - `seed_url` (Groww or similar discovery only)  
   - `amc_url` (preferred citation target)  
   - `category`  
   Keep domains on the `allowlist_domains` list (or extend allowlist intentionally).

2. **Corpus**  
   - Add `data/corpus/raw/<scheme>_amc.md` (optional but useful for audits).  
   - Add `data/corpus/cleaned/<scheme_id>.json` mirroring an existing cleaned file:  
     - Required topics: `expense_ratio`, `exit_load`, `min_sip`, `min_lump_sum`, `elss_lock_in`, `riskometer`, `benchmark`  
     - Shared topic `statements_process` comes from `data/corpus/cleaned/_shared_statements_process.json`  
     - Each fact: `text`, `source_url`, `source_trust` (`amc` | `amfi` | `sebi` | `seed_groww`), `doc_type`  
     - Prefer AMC URLs for citations; mark performance-only blocks with `is_performance_only` / `performance_note`.

3. **Query routing**  
   - Aliases in the registry drive `detect_scheme_id`.  
   - If intent rules hard-code in-corpus schemes (see `backend/app/guards/intent.py`), extend patterns so the new scheme is not labeled `OUT_OF_SCOPE`.  
   - Performance factsheet path uses registry `amc_url`.

4. **Ingest** — `python scripts/ingest.py` and confirm the new `scheme_id` appears in coverage / child counts.

5. **Tests** — add labeled cases to:  
   - `backend/tests/fixtures/phase3_golden.json`  
   - `backend/tests/fixtures/phase6_retrieval_golden.json`  
   - optionally compliance factual strings in `phase6_compliance.json`  
   Then run `.\scripts\test.ps1`.

6. **Docs** — update README scheme table, this runbook if process changes, and [`known-limitations.md`](./known-limitations.md) if scope wording changes.

---

## 3. Add or fix a topic chunk

Topics are defined in `backend/app/ingest/config_chunking.py` (`TOPIC_LABELS` / `REQUIRED_TOPICS`).

1. Edit the relevant fact under `data/corpus/cleaned/<scheme_id>.json` (or shared statements JSON).  
2. Keep child text in the target token band (see [`chunkingstrategy.md`](./chunkingstrategy.md)); prefer heading/label-quality prose over tiny stubs.  
3. Ensure `source_url` + `source_trust` match citation policy (AMC/AMFI/SEBI over Groww when both exist).  
4. Re-run ingest; confirm one authoritative child per `(scheme_id, topic)` (dup rate = 0).  
5. If retrieval labels change, update Phase 3/6 golden fixtures and re-run tests.  
6. Soft topic retry / BM25 boost: see [`retrievalstrategy.md`](./retrievalstrategy.md) before changing child size or overlap.

---

## 4. Environment quick reference

| Variable | Role |
|----------|------|
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | Chat generation (Groq OpenAI-compatible). Empty → extractive offline. |
| `EMBEDDING_*` | Child + query dense vectors. Must match active `meta.json` after ingest. |
| `DISCLAIMER` | Must stay `Facts-only. No investment advice.` |
| `CORPUS_DIR` / `INDEX_DIR` | Defaults: `data/corpus`, `data/index` |

Never commit `.env`. Use `.env.example` as the template.

---

## 5. Incident pointers

| Symptom | First check |
|---------|-------------|
| Wrong / empty facts | Corpus JSON + re-ingest; `coverage_report.json` |
| Advice-like answer | Phase 2 fixtures; `intent.py` / refusal copy |
| Missing citation | Formatter / cite module; Phase 6 compliance suite |
| PII in logs | PII guard + redacting filter (`test_phase6_privacy.py`) |
| Dense miss on keywords | Hybrid BM25 path; retrieval golden fixtures |
| Embed mismatch after key change | Re-ingest so query embedder matches index meta |

More cases: [`edgecases.md`](./edgecases.md).
