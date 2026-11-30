"""Fetch full Direct Growth catalogs from Groww for listed AMCs and curate corpus."""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "registry" / "sources.json"
CLEANED = ROOT / "data" / "corpus" / "cleaned"
RAW = ROOT / "data" / "corpus" / "raw"
NOTES = ROOT / "data" / "corpus" / "RESEARCH_NOTES.md"
AS_OF = "2026-11-30"

GROWW_SCHEME_API = "https://groww.in/v1/api/search/v1/derived/scheme"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

# Full catalogs for Groww AMC listing pages in the problem statement.
# HDFC stays limited to the five explicit scheme URLs (not the whole house).
AMC_HOUSES: list[dict[str, str]] = [
    {
        "fund_house": "Carnelian Mutual Fund",
        "amc": "Carnelian Mutual Fund",
        "amc_url": "https://carnelianmf.com/",
        "slug": "carnelian",
    },
    {
        "fund_house": "Choice Mutual Fund",
        "amc": "Choice Mutual Fund",
        "amc_url": "https://choicemf.com/",
        "slug": "choice",
    },
    {
        "fund_house": "Bajaj Finserv Mutual Fund",
        "amc": "Bajaj Finserv Mutual Fund",
        "amc_url": "https://www.bajajamc.com/",
        "slug": "bajaj_finserv",
    },
    {
        "fund_house": "Navi Mutual Fund",
        "amc": "Navi Mutual Fund",
        "amc_url": "https://www.navimutualfund.com/",
        "slug": "navi",
    },
    {
        "fund_house": "DSP Mutual Fund",
        "amc": "DSP Mutual Fund",
        "amc_url": "https://www.dspim.com/",
        "slug": "dsp",
    },
    {
        "fund_house": "Aditya Birla Sun Life Mutual Fund",
        "amc": "Aditya Birla Sun Life Mutual Fund",
        "amc_url": "https://mutualfund.adityabirlacapital.com/",
        "slug": "absl",
    },
    {
        "fund_house": "UTI Mutual Fund",
        "amc": "UTI Mutual Fund",
        "amc_url": "https://www.utimf.com/",
        "slug": "uti",
    },
    {
        "fund_house": "Canara Robeco Mutual Fund",
        "amc": "Canara Robeco Mutual Fund",
        "amc_url": "https://www.canararobeco.com/",
        "slug": "canara_robeco",
    },
    {
        "fund_house": "WhiteOak Capital Mutual Fund",
        "amc": "WhiteOak Capital Mutual Fund",
        "amc_url": "https://mf.whiteoakamc.com/",
        "slug": "whiteoak",
    },
    {
        "fund_house": "ITI Mutual Fund",
        "amc": "ITI Mutual Fund",
        "amc_url": "https://www.itiamc.com/",
        "slug": "iti",
    },
]

HDFC_KEEP = {
    "hdfc_large_cap_direct_growth",
    "hdfc_mid_cap_direct_growth",
    "hdfc_small_cap_direct_growth",
    "hdfc_multi_cap_direct_growth",
    "hdfc_silver_etf_fof_direct_growth",
}

_SRC = (
    "Source trust prefers official AMC disclosures over aggregator mirrors "
    "whenever both are available."
)
_DISCLAIMER = (
    "This FAQ reports disclosed scheme facts only and does not compare funds "
    "or recommend investments."
)


def fact_text(topic_lead: str, scheme: str, value_sentence: str) -> str:
    return (
        f"{topic_lead} For {scheme}, {value_sentence} "
        f"Facts as of {AS_OF}. {_DISCLAIMER} {_SRC}"
    )


def search_id_to_scheme_id(search_id: str) -> str:
    sid = (search_id or "").strip().lower().replace("-", "_")
    # Windows-safe + stable id: drop punctuation other than underscore
    sid = re.sub(r"[^a-z0-9_]+", "_", sid)
    sid = re.sub(r"_+", "_", sid).strip("_")
    return sid


def aliases_for(fund_name: str) -> list[str]:
    name = fund_name.strip()
    low = name.lower()
    out = [low, re.sub(r"\s+fund\b", "", low).strip()]
    # Drop trailing noise
    uniq: list[str] = []
    for a in out:
        a = re.sub(r"\s+", " ", a).strip()
        if a and a not in uniq and len(a) >= 6:
            uniq.append(a)
    return uniq


def is_elss(fund_name: str, sub_category: str | None) -> bool:
    blob = f"{fund_name} {sub_category or ''}".lower()
    return "elss" in blob or "tax saver" in blob or "tax-saver" in blob


def fetch_house_schemes(fund_house: str) -> list[dict]:
    client = httpx.Client(timeout=60, follow_redirects=True, headers=HEADERS)
    collected: dict[str, dict] = {}
    needle = fund_house.lower().replace(" mutual fund", "")
    with client:
        for page in range(0, 40):
            r = client.get(
                GROWW_SCHEME_API,
                params={
                    "available_for_investment": "true",
                    "doc_required": "false",
                    "page": str(page),
                    "plan_type": "Direct",
                    "q": "",
                    "size": "50",
                    "fund_house": fund_house,
                },
            )
            r.raise_for_status()
            content = r.json().get("content") or []
            if not content:
                break
            for c in content:
                fh = (c.get("fund_house") or c.get("amc") or "").lower()
                if needle not in fh and fund_house.lower() not in fh:
                    continue
                sid = c.get("search_id") or c.get("id")
                if not sid:
                    continue
                # Prefer Direct Growth / Direct Plan Growth only
                slug = str(sid).lower()
                if "direct" not in slug or "growth" not in slug:
                    continue
                if "idcw" in slug or "dividend" in slug:
                    continue
                collected[slug] = c
            if len(content) < 50:
                break
    return list(collected.values())


def make_cleaned(scheme: dict, meta: dict) -> dict:
    fund_name = (scheme.get("fund_name") or scheme.get("scheme_name") or "").strip()
    name = f"{fund_name} – Direct Growth"
    search_id = scheme.get("search_id") or scheme.get("id")
    seed = f"https://groww.in/mutual-funds/{search_id}"
    amc_url = meta["amc_url"]
    expense = scheme.get("expense_ratio")
    expense_s = f"{expense}%" if expense not in (None, "", "-") else "See AMC TER disclosure"
    exit_load = (scheme.get("exit_load") or "").strip() or "See AMC SID / factsheet"
    if exit_load in {"-", "NA", "N/A"}:
        exit_load = "Nil"
    sip = scheme.get("min_sip_investment")
    lump = scheme.get("min_investment_amount")
    sip_s = f"₹{sip}" if sip not in (None, "") else "See AMC / platform"
    lump_s = f"₹{lump}" if lump not in (None, "") else "See AMC / platform"
    risk = (scheme.get("risk") or "See AMC riskometer").strip()
    elss = is_elss(fund_name, scheme.get("sub_category"))
    elss_s = "3 years (ELSS)" if elss else "NA (not ELSS)"
    category = scheme.get("sub_category") or scheme.get("category") or "Unknown"
    benchmark = "See scheme SID / AMC factsheet (benchmark not on Groww listing seed)"

    return {
        "scheme_id": search_id_to_scheme_id(str(search_id)),
        "name": name,
        "plan": "Direct Growth",
        "amc": meta["amc"],
        "category": category,
        "facts_as_of": AS_OF,
        "sources": {"amc": amc_url, "seed": seed},
        "facts": {
            "expense_ratio": {
                "text": fact_text(
                    "Expense ratio / TER is the annual fee charged to manage the scheme, "
                    "expressed as a percentage of average net assets and reflected in the published NAV.",
                    name,
                    f"the Direct Growth TER disclosed on the cited Groww seed listing is {expense_s}.",
                ),
                "value": expense_s,
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "exit_load": {
                "text": fact_text(
                    "Exit load is a fee that may apply when units are redeemed or switched out "
                    "within a specified period from allotment.",
                    name,
                    f"the current disclosed exit load is: {exit_load}.",
                ),
                "value": exit_load,
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "min_sip": {
                "text": fact_text(
                    "Systematic Investment Plan (SIP) allows investing a fixed amount at regular intervals.",
                    name,
                    f"the minimum SIP amount published on the cited source is {sip_s}.",
                ),
                "value": sip_s,
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "min_lump_sum": {
                "text": fact_text(
                    "Lumpsum purchase means investing a one-time amount into the scheme instead of a SIP.",
                    name,
                    f"the minimum lumpsum / first investment amount published on the cited source is {lump_s}.",
                ),
                "value": lump_s,
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "elss_lock_in": {
                "text": fact_text(
                    "Equity Linked Savings Schemes (ELSS) carry a statutory three-year lock-in under tax-saving rules.",
                    name,
                    f"lock-in status is {elss_s}.",
                ),
                "value": elss_s,
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "riskometer": {
                "text": fact_text(
                    "SEBI product riskometer classifies mutual fund schemes by risk level for investor labelling.",
                    name,
                    f"the disclosed risk classification on the cited source is {risk}.",
                ),
                "value": risk,
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "benchmark": {
                "text": fact_text(
                    "A scheme benchmark is a market index used to compare scheme performance; "
                    "this FAQ does not compute returns.",
                    name,
                    f"{benchmark}. Open the AMC SID or factsheet via the citation URL for the official benchmark name.",
                ),
                "value": benchmark,
                "source_url": amc_url,
                "source_trust": "amc",
                "doc_type": "scheme_page",
            },
        },
        "performance_note": {
            "text": (
                f"Past performance figures for {name} may appear on AMC pages and aggregators. "
                "This facts-only assistant does not calculate, estimate, or quote returns, CAGR, or rankings. "
                "For performance data, open the official AMC scheme page or download the latest factsheet "
                "from the citation URL. Past performance is not a guarantee of future results."
            ),
            "source_url": amc_url,
            "is_performance_only": True,
        },
    }


def make_raw(cleaned: dict) -> str:
    f = cleaned["facts"]
    return f"""---
scheme_id: {cleaned['scheme_id']}
source_url: {cleaned['sources']['amc']}
source_trust: amc
doc_type: scheme_page
last_updated: {AS_OF}
plan: Direct
---

# {cleaned['name']}

## About
{cleaned['amc']} — {cleaned['category']} Direct Growth scheme curated from Groww seed listing.
Official / AMC landing: {cleaned['sources']['amc']}
Groww seed: {cleaned['sources']['seed']}

## Expense Ratio
Total Expense Ratio (TER)
{f['expense_ratio']['value']}

## Exit Load
{f['exit_load']['value']}

## Minimum SIP
Min SIP
{f['min_sip']['value']}

## Minimum Lump Sum
Minimum application amount for lumpsum investment
{f['min_lump_sum']['value']}

## Lock-in
Lock-in period
{f['elss_lock_in']['value']}

## Riskometer
Riskometer
{f['riskometer']['value']}

## Benchmark
{f['benchmark']['value']}

## Returns
Past performance tables are excluded from factual FAQ answers. Use the official AMC scheme page or factsheet for returns.

## Statements
Investors can download account statements via the AMC investor portal, RTA (CAMS/KFin), or MF Central on official channels only.
"""


def registry_entry(cleaned: dict, search_id: str) -> dict:
    fund = cleaned["name"].replace(" – Direct Growth", "")
    return {
        "scheme_id": cleaned["scheme_id"],
        "name": cleaned["name"],
        "amc": cleaned["amc"],
        "aliases": aliases_for(fund),
        "seed_url": f"https://groww.in/mutual-funds/{search_id}",
        "amc_url": cleaned["sources"]["amc"],
        "category": re.sub(r"[^a-z0-9]+", "_", cleaned["category"].lower()).strip("_")
        or "unknown",
    }


def main() -> None:
    CLEANED.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)

    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    hdfc_entries = [s for s in reg.get("schemes", []) if s["scheme_id"] in HDFC_KEEP]
    if len(hdfc_entries) != 5:
        raise SystemExit(f"Expected 5 HDFC schemes in registry, found {len(hdfc_entries)}")

    # Remove prior non-HDFC cleaned/raw files so catalog replace is clean.
    for path in CLEANED.glob("*.json"):
        if path.stem.startswith("hdfc_") or path.stem.startswith("_"):
            continue
        path.unlink()
    for path in RAW.glob("*.md"):
        if path.name.startswith("hdfc_") or path.name.startswith("_"):
            continue
        path.unlink()

    new_entries: list[dict] = []
    counts: dict[str, int] = {}

    for meta in AMC_HOUSES:
        schemes = fetch_house_schemes(meta["fund_house"])
        counts[meta["fund_house"]] = len(schemes)
        print(f"{meta['fund_house']}: {len(schemes)}")
        for scheme in schemes:
            cleaned = make_cleaned(scheme, meta)
            sid = cleaned["scheme_id"]
            search_id = scheme.get("search_id") or scheme.get("id")
            (CLEANED / f"{sid}.json").write_text(
                json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            raw_stem = sid.replace("_direct_growth", "_direct_amc")
            if not raw_stem.endswith("_amc"):
                raw_stem = f"{sid}_amc"
            (RAW / f"{raw_stem}.md").write_text(make_raw(cleaned), encoding="utf-8")
            new_entries.append(registry_entry(cleaned, str(search_id)))

    # Domains
    extra_domains = [
        "carnelianmf.com",
        "www.carnelianmf.com",
        "choicemf.com",
        "www.choicemf.com",
        "www.bajajamc.com",
        "bajajamc.com",
        "www.navimutualfund.com",
        "navimutualfund.com",
        "www.dspim.com",
        "dspim.com",
        "mutualfund.adityabirlacapital.com",
        "www.adityabirlacapital.com",
        "www.utimf.com",
        "utimf.com",
        "www.canararobeco.com",
        "canararobeco.com",
        "mf.whiteoakamc.com",
        "www.whiteoakamc.com",
        "whiteoakamc.com",
        "www.itiamc.com",
        "itiamc.com",
        "groww.in",
    ]
    reg["allowlist_domains"] = list(
        dict.fromkeys(list(reg.get("allowlist_domains", [])) + extra_domains)
    )
    # Disambiguate HDFC short aliases
    for s in hdfc_entries:
        s["aliases"] = [
            a
            for a in s.get("aliases", [])
            if a.lower()
            not in {
                "large cap direct growth",
                "mid cap direct growth",
                "small cap direct growth",
                "multi cap direct growth",
            }
        ]
        s.setdefault("amc", "HDFC Mutual Fund")

    # Dedupe new entries by scheme_id
    by_id = {e["scheme_id"]: e for e in new_entries}
    reg["schemes"] = hdfc_entries + list(by_id.values())
    reg["collected_at"] = AS_OF
    reg["facts_as_of"] = AS_OF
    REGISTRY.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    note = [
        "",
        f"## Full AMC catalog expansion ({AS_OF})",
        "",
        "Fetched Direct Growth schemes from Groww `fund_house` filter API for each AMC listing",
        "in the problem statement. HDFC remains the five explicit scheme URLs only.",
        "",
        "Counts:",
    ]
    for house, n in counts.items():
        note.append(f"- {house}: {n}")
    note.append(f"- HDFC (explicit schemes kept): {len(hdfc_entries)}")
    note.append(f"- Registry total: {len(reg['schemes'])}")
    note.extend(
        [
            "",
            "Facts are primarily Groww seed (`source_trust: seed_groww`). Benchmark names are often",
            "missing on the listing API and point readers to AMC SID/factsheet.",
            "",
        ]
    )
    existing = NOTES.read_text(encoding="utf-8") if NOTES.is_file() else ""
    marker = f"## Full AMC catalog expansion ({AS_OF})"
    if marker not in existing:
        NOTES.write_text(existing.rstrip() + "\n" + "\n".join(note), encoding="utf-8")
    else:
        # Replace prior block roughly by appending a refresh note
        NOTES.write_text(existing.rstrip() + "\n\n(refresh) " + "\n".join(note[3:]), encoding="utf-8")

    print(f"Registry schemes: {len(reg['schemes'])}")


if __name__ == "__main__":
    main()
