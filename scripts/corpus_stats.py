#!/usr/bin/env python3
import json
from pathlib import Path

from app.ingest.chunker import CHILD_TARGET_MAX

children = json.loads(Path("data/index/active/children.json").read_text(encoding="utf-8"))
factual = [c for c in children if not c.get("is_performance_only")]
band80 = sum(1 for c in factual if 80 <= c["token_count"] <= CHILD_TARGET_MAX)
avg = sum(c["token_count"] for c in factual) / len(factual)
print(f"factual={len(factual)} in_80_256={band80} ({band80/len(factual):.0%}) avg={avg:.1f}")
