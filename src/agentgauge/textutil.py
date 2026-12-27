"""Small text helpers shared by retrieval, the overlap judge and the mock provider."""

from __future__ import annotations

import re

_WORD = re.compile(r"[a-z0-9₹]+(?:[.,][0-9]+)*")
_CITATION = re.compile(r"\[(kb-[\w-]+)\]")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[₹])")

STOPWORDS = frozenset(
    """a an and are as at be but by can do does for from had has have how i if in into is it its me my
    of on or our so than that the their them then there these they this to was we were what when where
    which who why will with would you your about also any all not no""".split()
)

ABSTAIN_SENTENCE = "I don't have that information in the knowledge base."

_ABSTAIN = re.compile(
    r"(don't|do not|doesn't|does not|cannot|can't|unable to|couldn't|could not)\s+"
    r"(have|find|know|provide|answer|contain|include|locate|see|confirm)"
    r"|not\s+(available|stated|mentioned|specified|provided|included|listed|covered|disclosed|published)"
    r"|no\s+(information|details|mention|data)\b"
    r"|(isn't|is not|aren't|are not)\s+(in|part of|available in|mentioned in)\s+the\s+(knowledge base|passages)",
    re.IGNORECASE,
)


def tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def content_words(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 1]


def strip_citations(text: str) -> str:
    return re.sub(r"\s*\[kb-[\w-]+\]", "", text).strip()


def find_citations(text: str) -> list[str]:
    seen: list[str] = []
    for cid in _CITATION.findall(text):
        if cid not in seen:
            seen.append(cid)
    return seen


def split_sentences(text: str) -> list[str]:
    """Rule-based sentence splitter. Deterministic, so only verification is model-based."""
    parts: list[str] = []
    for block in re.split(r"\n+", text):
        block = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", block).strip()
        if not block:
            continue
        parts.extend(p.strip() for p in _SENTENCE_END.split(block) if p.strip())
    return [p for p in parts if len(content_words(p)) >= 2]


def is_abstention(text: str) -> bool:
    return bool(_ABSTAIN.search(text))


def _stem(word: str) -> str:
    for suffix in ("ing", "es", "s"):
        if word.endswith(suffix) and len(word) > len(suffix) + 2:
            return word[: -len(suffix)]
    return word


def stems(text: str) -> set[str]:
    return {_stem(w) for w in content_words(text)}


def support_ratio(sentence: str, source: str) -> float:
    """Share of the sentence's content words that also occur in the source."""
    words = stems(sentence)
    if not words:
        return 1.0
    return len(words & stems(source)) / len(words)
