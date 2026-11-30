"""Facts-only answer generation — Groq LLM when configured, else extractive."""

from __future__ import annotations

import json
import logging
import re
from urllib import error, request

from app.config import Settings, get_settings
from app.rag.expand import ExpandedContext

logger = logging.getLogger("mf_faq.rag.generate")

_SYSTEM = (
    "You are a facts-only mutual fund FAQ assistant for curated Direct Growth schemes "
    "(HDFC plus listed AMC catalogs in the corpus). "
    "Answer using ONLY the provided context. Do not invent numbers or URLs. "
    "Do not give investment advice, recommendations, or better/worse comparisons. "
    "Reply in at most 3 short sentences. No bullet lists."
)

_ADVICE_RE = re.compile(
    r"\b(should\s+you|recommend|better\s+than|worse\s+than|best\s+fund|"
    r"invest\s+now|suitable\s+for\s+you)\b",
    re.I,
)

_NUMBER_RE = re.compile(
    r"(?<![\w.])(?:₹\s*)?\d+(?:,\d{3})*(?:\.\d+)?%?|\bNA\b",
    re.I,
)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def cap_sentences(text: str, max_n: int = 3) -> str:
    sents = _sentences(text)
    if not sents:
        return ""
    return " ".join(sents[:max_n])


def strip_advice(text: str) -> str:
    sents = [s for s in _sentences(text) if not _ADVICE_RE.search(s)]
    return " ".join(sents) if sents else text


def numbers_supported(answer: str, *sources: str) -> bool:
    """Every numeric token in answer must appear in child or parent text."""
    blob = " ".join(sources)
    blob_norm = blob.replace(",", "")
    for m in _NUMBER_RE.finditer(answer):
        token = m.group(0).replace(",", "").replace(" ", "")
        if token.upper() == "NA":
            if not re.search(r"\bNA\b", blob, re.I):
                return False
            continue
        if token not in blob_norm and token not in blob:
            # allow bare number without % if source has number%
            bare = token.rstrip("%")
            if bare and bare in blob_norm:
                continue
            return False
    return True


def extractive_answer(ctx: ExpandedContext, question: str) -> str:
    """Offline generator: compress child (+ parent) into ≤3 factual sentences."""
    child = ctx.winning_child
    topic = (child.get("topic") or "").replace("_", " ")
    scheme = (child.get("scheme_id") or "").replace("_", " ")
    raw = (child.get("text") or ctx.context_text or "").strip()

    # Prefer first 1–2 dense sentences from child
    sents = _sentences(raw)
    keep: list[str] = []
    for s in sents:
        if len(keep) >= 2:
            break
        # Skip boilerplate disclaimers in corpus notes
        low = s.lower()
        if "this assistant" in low or "confirm the latest" in low:
            continue
        if "factual note for" in low and len(sents) > 1:
            continue
        keep.append(s)

    if not keep and sents:
        keep = sents[:2]
    if not keep:
        keep = [f"No detailed fact text was available for {topic} on {scheme}."]

    # Ensure scheme/topic framing in first sentence if missing
    first = keep[0]
    scheme_token = (scheme.split()[0].lower() if scheme else "")
    if scheme and scheme_token and scheme_token not in first.lower():
        first = f"For {scheme}: {first}"
        keep[0] = first

    draft = " ".join(keep[:3])
    draft = cap_sentences(draft, 3)
    return draft


def _llm_complete(prompt: str, settings: Settings) -> str | None:
    if not settings.llm_api_key:
        return None
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    body = {
        "model": settings.llm_model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ],
    }
    data = json.dumps(body).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.llm_api_key.strip()}",
            # Cloudflare (error 1010) often blocks bare urllib UA
            "User-Agent": "mf-faq-assistant/0.1",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload["choices"][0]["message"]["content"].strip()
    except (error.URLError, error.HTTPError, KeyError, IndexError, TimeoutError) as exc:
        logger.warning("llm_generate_failed: %s", exc)
        return None


def generate_answer(
    question: str,
    ctx: ExpandedContext,
    settings: Settings | None = None,
) -> str:
    settings = settings or get_settings()
    child_text = ctx.winning_child.get("text") or ""
    parent_text = ctx.context_text or ""

    prompt = (
        f"Question: {question}\n\n"
        f"Context (official facts only):\n{parent_text}\n\n"
        "Write at most 3 factual sentences answering the question from the context."
    )
    draft = _llm_complete(prompt, settings)
    if not draft:
        draft = extractive_answer(ctx, question)

    draft = strip_advice(draft)
    draft = cap_sentences(draft, 3)

    if not numbers_supported(draft, child_text, parent_text):
        # One repair: fall back to extractive (grounded in source numbers)
        draft = cap_sentences(strip_advice(extractive_answer(ctx, question)), 3)
        if not numbers_supported(draft, child_text, parent_text):
            # Last resort: quote first grounded sentence from child only
            for s in _sentences(child_text):
                if numbers_supported(s, child_text) or not _NUMBER_RE.search(s):
                    draft = cap_sentences(s, 3)
                    break

    return draft.strip()
