"""Scope-filtered lexical retrieval (constitution V / I8; research R4).

The scope filter runs **before** any scoring: passages of another case, or of the other
collection, are never scored, ranked or returned, whatever their relevance.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from app.modules.kb.documents import Passage

_NIQQUD_RE = re.compile(r"[֑-ׇ]")
_NON_WORD_RE = re.compile(r"[^\w]+", re.UNICODE)
_FINALS = str.maketrans({"ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"})

K1, B = 1.5, 0.75
DEFAULT_K = 4
# Drop weak matches: keep passages scoring at least this share of the best score.
RELATIVE_FLOOR = 0.25


@dataclass(frozen=True)
class Scope:
    kind: Literal["case", "public"]
    case_id: str | None = None

    def admits(self, passage: Passage) -> bool:
        if self.kind == "public":
            return passage.collection == "public"
        return passage.collection == "case" and passage.case_id == self.case_id


def normalize(text: str) -> str:
    text = _NIQQUD_RE.sub("", text)
    text = text.replace("_", " ")
    text = _NON_WORD_RE.sub(" ", text).translate(_FINALS).lower()
    return " ".join(text.split())


def features(text: str) -> Counter[str]:
    """Whole words plus character trigrams of each padded word (robust to Hebrew prefixes)."""
    counts: Counter[str] = Counter()
    for word in normalize(text).split():
        counts[f"w:{word}"] += 1
        padded = f" {word} "
        for i in range(len(padded) - 2):
            counts[padded[i : i + 3]] += 1
    return counts


def _bm25(query: Counter[str], docs: list[Counter[str]]) -> list[float]:
    n = len(docs)
    if n == 0:
        return []
    lengths = [sum(d.values()) for d in docs]
    avg = sum(lengths) / n or 1.0
    df: Counter[str] = Counter()
    for d in docs:
        df.update(d.keys())
    scores = []
    for d, length in zip(docs, lengths, strict=True):
        score = 0.0
        for term in query:
            tf = d.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / avg))
        scores.append(score)
    return scores


def retrieve(
    passages: list[Passage], scope: Scope, question: str, k: int = DEFAULT_K
) -> list[Passage]:
    """Filter to ``scope`` first, then rank; add override-linked passages from the same scope."""
    candidates = [p for p in passages if scope.admits(p)]  # filter BEFORE ranking (I8)
    if not candidates:
        return []
    query = features(question)
    scores = _bm25(query, [features(f"{p.section_title or ''} {p.text}") for p in candidates])
    best = max(scores, default=0.0)
    if best <= 0:
        return []
    ranked = sorted(
        (pair for pair in zip(scores, candidates, strict=True) if pair[0] >= best * RELATIVE_FLOOR),
        key=lambda pair: pair[0],
        reverse=True,
    )[:k]
    chosen = [p for _, p in ranked]

    by_id = {p.passage_id: p for p in candidates}  # only in-scope passages can be added
    seen = {p.passage_id for p in chosen}
    for p in list(chosen):
        for related_id in p.related:
            related = by_id.get(related_id)
            if related is not None and related_id not in seen:
                chosen.append(related)
                seen.add(related_id)
    return chosen
