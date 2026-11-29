#!/usr/bin/env python3
from collections import Counter
from pathlib import Path

from app.ingest.chunker import build_chunks
from app.ingest.validate import validate_chunks

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ch, pa = build_chunks(
        ROOT / "data/corpus/raw",
        ROOT / "data/corpus/cleaned",
        ROOT / "data/registry/sources.json",
    )
    print("children", len(ch), "parents", len(pa))
    print("methods", Counter(c["split_method"] for c in ch))
    print(
        "trust",
        Counter(c["source_trust"] for c in ch if not c.get("is_performance_only")),
    )
    schemes = [
        "hdfc_large_cap_direct_growth",
        "hdfc_mid_cap_direct_growth",
        "hdfc_small_cap_direct_growth",
        "hdfc_multi_cap_direct_growth",
        "hdfc_silver_etf_fof_direct_growth",
    ]
    report = validate_chunks(ch, pa, schemes)
    print("ok", report["ok"])
    print("errors", report["errors"][:15])
    for c in ch:
        if c["topic"] == "expense_ratio" and "large" in c["scheme_id"]:
            print(
                "large TER",
                c["source_trust"],
                c["split_method"],
                c["token_count"],
            )
            break
    for c in ch:
        if c["topic"] == "exit_load" and "mid" in c["scheme_id"]:
            print("mid exit", c["source_trust"], c["text"][:140])
            break


if __name__ == "__main__":
    main()
