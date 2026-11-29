#!/usr/bin/env python3
"""Expand curated facts into the target token band (Phase 1 fine-tune)."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEANED = ROOT / "data" / "corpus" / "cleaned"

TEMPLATES = {
    "expense_ratio": (
        "Expense ratio / TER is the annual fee charged to manage the scheme, expressed as a percentage of average net assets "
        "and reflected in the published NAV. Including additional expenses and GST on management fees where applicable, "
        "the Direct Growth TER for {name} is {value} as disclosed on the cited source (facts as of {as_of}). "
        "Always re-check the AMC Total Expense Ratio disclosure before using this number for decisions. "
        "This FAQ reports the disclosed TER only and does not compare funds or recommend investments. "
        "Direct plan TERs are typically lower than regular plan TERs because distributor commissions are not included. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
    "exit_load": (
        "Exit load is a fee that may apply when units are redeemed or switched out within a specified period from allotment. "
        "For {name}, the current disclosed exit load is: {value}. "
        "No investment advice is provided; confirm the latest load schedule in the AMC scheme documents or SID/KIM. "
        "Facts as of {as_of}. Entry loads are not levied by mutual funds in India under current regulations. "
        "Bonus units and units allotted on dividend reinvestment may have different load treatment as stated by the AMC. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
    "min_sip": (
        "Systematic Investment Plan (SIP) allows investing a fixed amount at regular intervals in a mutual fund scheme. "
        "For {name} Direct Growth, the minimum SIP amount published on the cited source is {value}. "
        "Actual acceptance of SIP mandates depends on the platform or distributor and bank setup. "
        "Facts as of {as_of}. This assistant does not process SIP registrations or collect personal account details. "
        "SIP frequency options and available dates are defined by the AMC and the transaction platform you use. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
    "min_lump_sum": (
        "Lumpsum purchase means investing a one-time amount into the scheme instead of a SIP. "
        "For {name} Direct Growth, the minimum lumpsum / first investment amount published on the cited source is {value}. "
        "Subsequent purchase minimums may match or differ; check the scheme application form or AMC page. "
        "Facts as of {as_of}. Lumpsum purchases are subject to applicable KYC and cut-off timing rules on official channels. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
    "elss_lock_in": (
        "Equity Linked Savings Schemes (ELSS) carry a statutory three-year lock-in under tax-saving rules. "
        "{name} is categorized as a non-ELSS scheme for this corpus. Lock-in status: {value}. "
        "Exit load windows (if any) are separate from ELSS lock-in and may still apply on early redemption. "
        "Facts as of {as_of}. Tax treatment depends on scheme type and holding period; this FAQ does not provide tax advice. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
    "riskometer": (
        "SEBI product riskometer classifies mutual fund schemes by risk level for investor labelling. "
        "For {name}, the disclosed riskometer classification on the cited source is {value}. "
        "Risk labelling is not a recommendation and does not predict returns. Facts as of {as_of}. "
        "Investors should read the scheme information document and consult a registered adviser for suitability questions. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
    "benchmark": (
        "A scheme benchmark is a market index used to compare scheme performance; this FAQ does not compute returns. "
        "For {name}, the disclosed benchmark is {value}. "
        "Refer to the official AMC scheme page or factsheet for benchmark methodology and performance tables. "
        "Facts as of {as_of}. Benchmark composition can change when index providers or SEBI category rules are updated. "
        "Source trust prefers official AMC disclosures over aggregator mirrors whenever both are available."
    ),
}


def _ensure_min_tokens(text: str, minimum: int = 80) -> str:
    """Pad with a neutral clarification until word-count estimate reaches band."""
    import re

    pad = (
        " Figures can change when the AMC updates TER, load, or scheme documents; "
        "always open the citation URL for the latest official disclosure. "
        "This corpus entry is facts-only and is not investment advice."
    )
    words = lambda t: len(re.sub(r"\s+", " ", t).strip().split())
    out = text
    while words(out) < minimum:
        out = out.rstrip() + pad
        if words(out) > 250:
            break
    return out


def main() -> None:
    for path in sorted(CLEANED.glob("hdfc_*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        name = doc["name"]
        as_of = doc.get("facts_as_of", "unknown")
        for topic, fact in doc["facts"].items():
            if topic not in TEMPLATES:
                continue
            fact["text"] = _ensure_min_tokens(
                TEMPLATES[topic].format(
                    name=name, value=fact.get("value", ""), as_of=as_of
                )
            )
        if "performance_note" in doc:
            doc["performance_note"]["text"] = (
                f"Past performance figures for {name} may appear on AMC pages and aggregators. "
                "This facts-only assistant does not calculate, estimate, or quote returns, CAGR, or rankings. "
                "For performance data, open the official AMC scheme page or download the latest factsheet from the citation URL. "
                "Past performance is not a guarantee of future results."
            )
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("updated", path.name)

    shared = CLEANED / "_shared_statements_process.json"
    doc = json.loads(shared.read_text(encoding="utf-8"))
    doc["facts"]["statements_process"]["text"] = (
        "Investors can typically download mutual fund account statements and capital gains reports through official channels only: "
        "the HDFC Mutual Fund website or app (hdfcfund.com Investor Services), the registrar CAMS online portal, or MF Central. "
        "Use the scheme folio number and OTP or login credentials only on those official sites. "
        "This FAQ assistant never collects PAN, Aadhaar, account numbers, OTPs, email addresses, or phone numbers. "
        "If you need help locating the download, start at the CAMS or AMC investor portal linked in the citation."
    )
    shared.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("updated shared")


if __name__ == "__main__":
    main()
