from __future__ import annotations

"""Local learning helpers for Cevita.

The current product stage avoids hidden cloud calls and uncontrolled token use.
It relies on local SQLite/FTS, JSONL, source files, deterministic promotion
rules, and explicit quality gates. Later versions can add explicitly
authorized local backends for embeddings, OCR, screenshot checks and optional
local small models.
"""

from collections import Counter
from typing import Iterable


def keyword_summary(texts: Iterable[str], limit: int = 20) -> list[str]:
    counter: Counter[str] = Counter()
    for text in texts:
        for token in text.replace("\n", " ").split():
            token = token.strip(".,;:!?()[]{}<>`\"'，。；：！？（）【】")
            if len(token) >= 2:
                counter[token] += 1
    return [word for word, _ in counter.most_common(limit)]

