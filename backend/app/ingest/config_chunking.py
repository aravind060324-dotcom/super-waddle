"""Chunking defaults from docs/chunkingstrategy.md §13."""

CHILD_TOKENS_TARGET_MIN = 80
CHILD_TOKENS_TARGET_MAX = 256
CHILD_TOKENS_HARD_MAX = 320
CHILD_TOKENS_MIN = 40
PARENT_TOKENS_TARGET_MAX = 800
PARENT_TOKENS_HARD_MAX = 1024
OVERLAP_TOKENS_ON_FORCED_SPLIT = 48
WINDOW_FALLBACK_SIZE = 200
WINDOW_FALLBACK_STRIDE = 150

TOPIC_LABELS: dict[str, tuple[str, ...]] = {
    "expense_ratio": (
        "expense ratio",
        "total expense ratio",
        "ter",
        "total expense ration",  # common AMC typo
    ),
    "exit_load": ("exit load", "redemption load"),
    "min_sip": ("minimum sip", "min sip", "sip amount", "min. for sip"),
    "min_lump_sum": (
        "minimum lump sum",
        "minimum lumpsum",
        "min lump",
        "minimum investment",
        "min. for 1st investment",
        "additional purchase",
    ),
    "elss_lock_in": ("lock-in", "lock in", "elss"),
    "riskometer": ("riskometer", "risk level", "product risk", "very high risk"),
    "benchmark": ("benchmark", "benchmark index", "total return index", "tri)"),
    "statements_process": (
        "account statement",
        "capital gains",
        "download statement",
        "statements",
    ),
}

PERFORMANCE_CUES = (
    "returns",
    "cagr",
    "past performance",
    "scheme returns",
    "historic returns",
    "would've become",
)

TRUST_RANK = {"sebi": 0, "amfi": 1, "amc": 2, "seed_groww": 3}

REQUIRED_TOPICS = (
    "expense_ratio",
    "exit_load",
    "min_sip",
    "min_lump_sum",
    "elss_lock_in",
    "riskometer",
    "benchmark",
)
