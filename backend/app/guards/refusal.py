"""Refusal and performance-link response builders."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from app.config import PROJECT_ROOT, get_settings
from app.schemas.response import (
    DISCLAIMER_DEFAULT,
    Citation,
    ResponsePayload,
    ResponseType,
)


@lru_cache
def load_registry() -> dict[str, Any]:
    path = PROJECT_ROOT / "data" / "registry" / "sources.json"
    return json.loads(path.read_text(encoding="utf-8"))


def educational_citation(prefer: str = "amfi") -> Citation:
    reg = load_registry()
    edu = reg.get("educational", {})
    item = edu.get(prefer) or edu.get("sebi") or next(iter(edu.values()))
    return Citation(url=item["url"], label=item.get("label", "Official source"))


def detect_scheme_id(text: str) -> str | None:
    q = text.lower()
    # Prefer longer aliases first
    candidates: list[tuple[int, str]] = []
    for scheme in load_registry().get("schemes", []):
        aliases = [scheme.get("name", "")] + list(scheme.get("aliases", []))
        for alias in aliases:
            a = alias.lower().strip()
            if a and a in q:
                candidates.append((len(a), scheme["scheme_id"]))
    if not candidates:
        # Heuristic tokens
        mapping = [
            ("silver", "hdfc_silver_etf_fof_direct_growth"),
            ("multi cap", "hdfc_multi_cap_direct_growth"),
            ("multicap", "hdfc_multi_cap_direct_growth"),
            ("small cap", "hdfc_small_cap_direct_growth"),
            ("smallcap", "hdfc_small_cap_direct_growth"),
            ("mid cap", "hdfc_mid_cap_direct_growth"),
            ("midcap", "hdfc_mid_cap_direct_growth"),
            ("large cap", "hdfc_large_cap_direct_growth"),
            ("largecap", "hdfc_large_cap_direct_growth"),
        ]
        for key, sid in mapping:
            if key in q and "hdfc" in q:
                return sid
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]


def factsheet_for_scheme(scheme_id: str | None) -> tuple[Citation, str | None]:
    """Return AMC scheme page citation + last_updated hint if known."""
    reg = load_registry()
    as_of = reg.get("facts_as_of")
    if scheme_id:
        for s in reg.get("schemes", []):
            if s["scheme_id"] == scheme_id:
                return (
                    Citation(url=s["amc_url"], label=f"{s['name']} — AMC page"),
                    as_of,
                )
    # Default: HDFC fund home / large cap as generic official landing
    return (
        Citation(
            url="https://www.hdfcfund.com/",
            label="HDFC Mutual Fund — official site",
        ),
        as_of,
    )


def privacy_refusal(thread_id: str = "gate") -> ResponsePayload:
    settings = get_settings()
    return ResponsePayload(
        thread_id=thread_id,
        type=ResponseType.PRIVACY_REFUSAL,
        text=(
            "I cannot collect or process personal identifiers such as PAN, Aadhaar, "
            "account numbers, OTPs, email addresses, or phone numbers. "
            "Please ask a factual mutual fund question without sharing personal details."
        ),
        citation=educational_citation("sebi"),
        last_updated=None,
        disclaimer=settings.disclaimer or DISCLAIMER_DEFAULT,
    )


def advisory_refusal(thread_id: str = "gate") -> ResponsePayload:
    settings = get_settings()
    return ResponsePayload(
        thread_id=thread_id,
        type=ResponseType.REFUSAL,
        text=(
            "I provide facts only and cannot give investment advice or fund recommendations. "
            "Ask about objective details such as expense ratio, exit load, or minimum SIP. "
            "For investor education, see the linked AMFI resource."
        ),
        citation=educational_citation("amfi"),
        last_updated=None,
        disclaimer=settings.disclaimer or DISCLAIMER_DEFAULT,
    )


def out_of_scope_refusal(thread_id: str = "gate", reason: str | None = None) -> ResponsePayload:
    settings = get_settings()
    base = (
        "That question is outside this assistant’s facts-only HDFC scheme corpus "
        "(selected Direct Growth schemes only). "
    )
    extra = reason or (
        "Try a factual question about expense ratio, exit load, SIP, "
        "riskometer, or benchmark."
    )
    return ResponsePayload(
        thread_id=thread_id,
        type=ResponseType.REFUSAL,
        text=f"{base}{extra}",
        citation=educational_citation("sebi"),
        last_updated=None,
        disclaimer=settings.disclaimer or DISCLAIMER_DEFAULT,
    )


def performance_link_response(query: str, thread_id: str = "gate") -> ResponsePayload:
    """Link-only path — never invent return numbers."""
    settings = get_settings()
    scheme_id = detect_scheme_id(query)
    citation, last_updated = factsheet_for_scheme(scheme_id)
    name_bit = "the scheme" if not scheme_id else scheme_id.replace("_", " ")
    text = (
        f"I do not calculate or quote returns for {name_bit}. "
        "Please use the official AMC scheme page or factsheet for performance figures. "
        "Past performance is not a guarantee of future results."
    )
    if last_updated:
        text = f"{text}\n\nLast updated from sources: {last_updated}"
    return ResponsePayload(
        thread_id=thread_id,
        type=ResponseType.PERFORMANCE_LINK,
        text=text,
        citation=citation,
        last_updated=last_updated,
        disclaimer=settings.disclaimer or DISCLAIMER_DEFAULT,
    )


def assert_single_citation(payload: ResponsePayload) -> None:
    if payload.citation is None:
        raise ValueError("refusal/performance responses must include exactly one citation")
    # Citation is a single object by schema — ensure URL present
    if not payload.citation.url:
        raise ValueError("citation url missing")
