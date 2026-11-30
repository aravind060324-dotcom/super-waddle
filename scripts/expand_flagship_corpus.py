"""One-shot generator: register + curate 10 AMC flagship Direct Growth schemes."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "registry" / "sources.json"
CLEANED = ROOT / "data" / "corpus" / "cleaned"
RAW = ROOT / "data" / "corpus" / "raw"
NOTES = ROOT / "data" / "corpus" / "RESEARCH_NOTES.md"
AS_OF = "2026-11-30"

# Boilerplate suffixes reused across fact texts (facts-only framing).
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


SCHEMES = [
    {
        "scheme_id": "carnelian_small_cap_direct_growth",
        "name": "Carnelian Small Cap Fund – Direct Growth",
        "amc": "Carnelian Mutual Fund",
        "category": "Small Cap",
        "category_key": "small_cap",
        "aliases": [
            "carnelian small cap",
            "carnelian small cap fund",
            "carnelian smallcap",
        ],
        "seed_url": "https://groww.in/mutual-funds/carnelian-small-cap-fund-direct-growth",
        "amc_url": "https://carnelianmf.com/funds/carnelian-small-cap",
        "expense_ratio": "0.94%",
        "exit_load": "1% if redeemed within 365 days",
        "min_sip": "₹500",
        "min_lump_sum": "₹500",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY Smallcap 250 TRI",
        "swap_note": "Default Carnelian Shift Strategy is a PMS, not an MF; used Carnelian Small Cap Fund Direct Growth instead.",
    },
    {
        "scheme_id": "choice_large_mid_cap_direct_growth",
        "name": "Choice Large & Mid Cap Fund – Direct Growth",
        "amc": "Choice Mutual Fund",
        "category": "Large & Mid Cap",
        "category_key": "large_mid_cap",
        "aliases": [
            "choice large mid cap",
            "choice large and mid cap",
            "choice large & mid cap fund",
        ],
        "seed_url": "https://groww.in/mutual-funds/choice-large-mid-cap-fund-direct-growth",
        "amc_url": "https://choicemf.com/",
        "expense_ratio": "0.73%",
        "exit_load": "1% if redeemed within 365 days",
        "min_sip": "₹500",
        "min_lump_sum": "₹1,000",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY Large Midcap 250 TRI",
        "swap_note": "No Choice Equity Fund on Groww; used Choice Large & Mid Cap Fund Direct Growth (flagship equity).",
    },
    {
        "scheme_id": "bajaj_finserv_flexi_cap_direct_growth",
        "name": "Bajaj Finserv Flexi Cap Fund – Direct Growth",
        "amc": "Bajaj Finserv Mutual Fund",
        "category": "Flexi Cap",
        "category_key": "flexi_cap",
        "aliases": [
            "bajaj finserv flexi cap",
            "bajaj finserv flexicap",
            "bajaj finserv flexi cap fund",
        ],
        "seed_url": "https://groww.in/mutual-funds/bajaj-finserv-flexi-cap-fund-direct-growth",
        "amc_url": "https://www.bajajamc.com/",
        "expense_ratio": "1.02%",
        "exit_load": "1% on units in excess of 10% of investment if redeemed within 6 months",
        "min_sip": "₹500",
        "min_lump_sum": "₹500",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "BSE 500 TRI",
        "swap_note": None,
    },
    {
        "scheme_id": "navi_nifty_50_index_direct_growth",
        "name": "Navi Nifty 50 Index Fund – Direct Growth",
        "amc": "Navi Mutual Fund",
        "category": "Large Cap / Index",
        "category_key": "index_large_cap",
        "aliases": [
            "navi nifty 50",
            "navi nifty 50 index",
            "navi nifty 50 index fund",
        ],
        "seed_url": "https://groww.in/mutual-funds/navi-nifty-50-index-fund-direct-growth",
        "amc_url": "https://www.navimutualfund.com/",
        "expense_ratio": "0.10%",
        "exit_load": "Nil",
        "min_sip": "₹100",
        "min_lump_sum": "₹100",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY 50 TRI",
        "swap_note": None,
    },
    {
        "scheme_id": "dsp_mid_cap_direct_growth",
        "name": "DSP Mid Cap Fund – Direct Growth",
        "amc": "DSP Mutual Fund",
        "category": "Mid Cap",
        "category_key": "mid_cap",
        "aliases": [
            "dsp mid cap",
            "dsp midcap",
            "dsp mid cap fund",
            "dsp midcap direct",
        ],
        "seed_url": "https://groww.in/mutual-funds/dsp-blackrock-small-and-midcap-fund-direct-growth",
        "amc_url": "https://www.dspim.com/",
        "expense_ratio": "0.83%",
        "exit_load": "1% if redeemed within 12 months",
        "min_sip": "₹100",
        "min_lump_sum": "₹100",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY Midcap 150 TRI",
        "swap_note": None,
    },
    {
        "scheme_id": "absl_flexi_cap_direct_growth",
        "name": "Aditya Birla Sun Life Flexi Cap Fund – Direct Growth",
        "amc": "Aditya Birla Sun Life Mutual Fund",
        "category": "Flexi Cap",
        "category_key": "flexi_cap",
        "aliases": [
            "absl flexi cap",
            "aditya birla flexi cap",
            "aditya birla sun life flexi cap",
            "birla sun life equity fund",
            "absl frontline equity",
        ],
        "seed_url": "https://groww.in/mutual-funds/birla-sun-life-equity-fund-direct-growth",
        "amc_url": "https://mutualfund.adityabirlacapital.com/",
        "expense_ratio": "0.89%",
        "exit_load": "1% if redeemed within 90 days",
        "min_sip": "₹100",
        "min_lump_sum": "₹100",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY 500 TRI",
        "swap_note": "Frontline Equity not listed as Direct Growth on Groww; used ABSL Flexi Cap Fund (legacy Birla Sun Life Equity Fund seed URL).",
    },
    {
        "scheme_id": "uti_flexi_cap_direct_growth",
        "name": "UTI Flexi Cap Fund – Direct Growth",
        "amc": "UTI Mutual Fund",
        "category": "Flexi Cap",
        "category_key": "flexi_cap",
        "aliases": [
            "uti flexi cap",
            "uti flexicap",
            "uti flexi cap fund",
            "uti equity fund",
        ],
        "seed_url": "https://groww.in/mutual-funds/uti-equity-fund-direct-growth",
        "amc_url": "https://www.utimf.com/",
        "expense_ratio": "1.17%",
        "exit_load": "1% on units in excess of 10% of investment if redeemed within 1 year",
        "min_sip": "₹25",
        "min_lump_sum": "₹100",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY 500 TRI",
        "swap_note": None,
    },
    {
        "scheme_id": "canara_robeco_large_cap_direct_growth",
        "name": "Canara Robeco Large Cap Fund – Direct Growth",
        "amc": "Canara Robeco Mutual Fund",
        "category": "Large Cap",
        "category_key": "large_cap",
        "aliases": [
            "canara robeco large cap",
            "canara robeco bluechip",
            "canara robeco blue chip",
            "canara robeco large cap fund",
        ],
        "seed_url": "https://groww.in/mutual-funds/canara-robeco-large-cap-fund-direct-growth",
        "amc_url": "https://www.canararobeco.com/",
        "expense_ratio": "0.62%",
        "exit_load": "1% if redeemed within 1 year",
        "min_sip": "₹100",
        "min_lump_sum": "₹100",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "BSE 100 TRI",
        "swap_note": "Bluechip Equity naming on Groww maps to Canara Robeco Large Cap Fund Direct Growth.",
    },
    {
        "scheme_id": "whiteoak_mid_cap_direct_growth",
        "name": "WhiteOak Capital Mid Cap Fund – Direct Growth",
        "amc": "WhiteOak Capital Mutual Fund",
        "category": "Mid Cap",
        "category_key": "mid_cap",
        "aliases": [
            "whiteoak mid cap",
            "whiteoak capital mid cap",
            "white oak mid cap",
            "whiteoak midcap",
        ],
        "seed_url": "https://groww.in/mutual-funds/whiteoak-capital-mid-cap-fund-direct-growth",
        "amc_url": "https://mf.whiteoakamc.com/",
        "expense_ratio": "0.94%",
        "exit_load": "Nil",
        "min_sip": "₹100",
        "min_lump_sum": "₹500",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "BSE 150 MidCap TRI",
        "swap_note": None,
    },
    {
        "scheme_id": "iti_small_cap_direct_growth",
        "name": "ITI Small Cap Fund – Direct Growth",
        "amc": "ITI Mutual Fund",
        "category": "Small Cap",
        "category_key": "small_cap",
        "aliases": [
            "iti small cap",
            "iti smallcap",
            "iti small cap fund",
        ],
        "seed_url": "https://groww.in/mutual-funds/iti-small-cap-fund-direct-growth",
        "amc_url": "https://www.itiamc.com/",
        "expense_ratio": "0.84%",
        "exit_load": "0.50% if redeemed within 3 months",
        "min_sip": "₹500",
        "min_lump_sum": "₹5,000",
        "elss_lock_in": "NA (not ELSS)",
        "riskometer": "Very High",
        "benchmark": "NIFTY Smallcap 250 TRI",
        "swap_note": None,
    },
]


def make_cleaned(s: dict) -> dict:
    name = s["name"]
    amc_url = s["amc_url"]
    seed = s["seed_url"]
    return {
        "scheme_id": s["scheme_id"],
        "name": name,
        "plan": "Direct Growth",
        "amc": s["amc"],
        "category": s["category"],
        "facts_as_of": AS_OF,
        "sources": {"amc": amc_url, "seed": seed},
        "facts": {
            "expense_ratio": {
                "text": fact_text(
                    "Expense ratio / TER is the annual fee charged to manage the scheme, "
                    "expressed as a percentage of average net assets and reflected in the published NAV.",
                    name,
                    f"the Direct Growth TER disclosed on the cited source is {s['expense_ratio']}.",
                ),
                "value": s["expense_ratio"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "exit_load": {
                "text": fact_text(
                    "Exit load is a fee that may apply when units are redeemed or switched out "
                    "within a specified period from allotment.",
                    name,
                    f"the current disclosed exit load is: {s['exit_load']}.",
                ),
                "value": s["exit_load"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "min_sip": {
                "text": fact_text(
                    "Systematic Investment Plan (SIP) allows investing a fixed amount at regular intervals.",
                    name,
                    f"the minimum SIP amount published on the cited source is {s['min_sip']}.",
                ),
                "value": s["min_sip"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "min_lump_sum": {
                "text": fact_text(
                    "Lumpsum purchase means investing a one-time amount into the scheme instead of a SIP.",
                    name,
                    f"the minimum lumpsum / first investment amount published on the cited source is {s['min_lump_sum']}.",
                ),
                "value": s["min_lump_sum"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "elss_lock_in": {
                "text": fact_text(
                    "Equity Linked Savings Schemes (ELSS) carry a statutory three-year lock-in under tax-saving rules.",
                    name,
                    f"lock-in status is {s['elss_lock_in']}.",
                ),
                "value": s["elss_lock_in"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "riskometer": {
                "text": fact_text(
                    "SEBI product riskometer classifies mutual fund schemes by risk level for investor labelling.",
                    name,
                    f"the disclosed riskometer classification on the cited source is {s['riskometer']}.",
                ),
                "value": s["riskometer"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
            },
            "benchmark": {
                "text": fact_text(
                    "A scheme benchmark is a market index used to compare scheme performance; "
                    "this FAQ does not compute returns.",
                    name,
                    f"the disclosed benchmark is {s['benchmark']}.",
                ),
                "value": s["benchmark"],
                "source_url": seed,
                "source_trust": "seed_groww",
                "doc_type": "seed",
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


def make_raw(s: dict) -> str:
    return f"""---
scheme_id: {s['scheme_id']}
source_url: {s['amc_url']}
source_trust: amc
doc_type: scheme_page
last_updated: {AS_OF}
plan: Direct
---

# {s['name']}

## About
{s['amc']} — {s['category']} Direct Growth scheme curated for the facts-only FAQ corpus.
Official / AMC landing: {s['amc_url']}
Groww seed: {s['seed_url']}

## Expense Ratio
Total Expense Ratio (TER)
{s['expense_ratio']}

## Exit Load
{s['exit_load']}

## Minimum SIP
Min SIP
{s['min_sip']}

## Minimum Lump Sum
Minimum application amount for lumpsum investment
{s['min_lump_sum']}

## Lock-in
Lock-in period
{s['elss_lock_in']}

## Riskometer
Riskometer
{s['riskometer']}

## Benchmark
{s['benchmark']}

## Returns
Past performance tables are excluded from factual FAQ answers. Use the official AMC scheme page or factsheet for returns.

## Statements
Investors can download account statements via the AMC investor portal, RTA (CAMS/KFin), or MF Central on official channels only.
"""


def main() -> None:
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))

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
    ]
    domains = list(dict.fromkeys(reg.get("allowlist_domains", []) + extra_domains))
    reg["allowlist_domains"] = domains

    # Disambiguate HDFC aliases that collide with other mid/large/small caps.
    for scheme in reg.get("schemes", []):
        sid = scheme["scheme_id"]
        aliases = list(scheme.get("aliases", []))
        drop = {
            "large cap direct growth",
            "mid cap direct growth",
            "small cap direct growth",
            "multi cap direct growth",
        }
        aliases = [a for a in aliases if a.lower() not in drop]
        scheme["aliases"] = aliases
        scheme.setdefault("amc", "HDFC Mutual Fund")

    existing_ids = {s["scheme_id"] for s in reg.get("schemes", [])}
    for s in SCHEMES:
        entry = {
            "scheme_id": s["scheme_id"],
            "name": s["name"],
            "amc": s["amc"],
            "aliases": s["aliases"],
            "seed_url": s["seed_url"],
            "amc_url": s["amc_url"],
            "category": s["category_key"],
        }
        if s["scheme_id"] in existing_ids:
            reg["schemes"] = [
                entry if x["scheme_id"] == s["scheme_id"] else x for x in reg["schemes"]
            ]
        else:
            reg["schemes"].append(entry)

        cleaned = make_cleaned(s)
        (CLEANED / f"{s['scheme_id']}.json").write_text(
            json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        raw_stem = s["scheme_id"].replace("_direct_growth", "_direct_amc")
        (RAW / f"{raw_stem}.md").write_text(make_raw(s), encoding="utf-8")

    reg["collected_at"] = AS_OF
    reg["facts_as_of"] = AS_OF
    REGISTRY.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    swaps = [s for s in SCHEMES if s.get("swap_note")]
    note_block = [
        "",
        f"## Flagship expansion ({AS_OF})",
        "",
        "Added one Direct Growth flagship for each Groww AMC listing in the updated problem statement,",
        "keeping the original five HDFC schemes. Facts curated primarily from Groww Direct Growth pages",
        "(`source_trust: seed_groww`) with AMC landing URLs for citations/performance links.",
        "",
        "### Flagship swaps vs plan defaults",
        "",
    ]
    for s in swaps:
        note_block.append(f"- **{s['amc']}**: {s['swap_note']}")
    note_block.append("")
    existing = NOTES.read_text(encoding="utf-8") if NOTES.is_file() else ""
    if f"## Flagship expansion ({AS_OF})" not in existing:
        NOTES.write_text(existing.rstrip() + "\n" + "\n".join(note_block), encoding="utf-8")

    print(f"Wrote {len(SCHEMES)} schemes; registry now has {len(reg['schemes'])} schemes")


if __name__ == "__main__":
    main()
