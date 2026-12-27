"""Small text helpers shared by retrieval, the overlap judge and the mock provider."""

from __future__ import annotations

import re

_WORD = re.compile(r"[a-z0-9₹]+(?:[.,][0-9]+)*")
_CITATION_GROUP = re.compile(r"\[([^\[\]]*\bkb-[^\[\]]*)\]", re.IGNORECASE)
_CITATION_ID = re.compile(r"kb-[\w-]+", re.IGNORECASE)
_ABBREVIATIONS = re.compile(r"\b(Rs|e\.g|i\.e|etc|vs|Mr|Ms|Dr|No|U\.S)\.\s+", re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[₹])")

STOPWORDS = frozenset(
    """a an and are as at be but by can do does for from had has have how i if in into is it its me my
    of on or our so than that the their them then there these they this to was we were what when where
    which who why will with would you your about also any all not no""".split()
)

ABSTAIN_SENTENCE = "I don't have that information in the knowledge base."

# A refusal speaks about the assistant or its sources, not about the subject. "Refunds are not available"
# is an answer; "The passages do not mention refunds" is a refusal.
_ABSTAIN = re.compile(
    r"\b(i|we)\s+(don't|do not|cannot|can't|am unable to|are unable to|couldn't|could not)\s+"
    r"(have|find|know|provide|answer|locate|see|confirm)\b"
    r"|\bunable to answer\b"
    r"|\b(passages?|knowledge base|context|sources?|provided information)\b[^.!?]{0,60}?"
    r"\b(do not|does not|don't|doesn't|no)\s+(mention|contain|include|say|state|cover|provide|have|information|details)"
    r"|\b(not|isn't|aren't)\s+(available|stated|mentioned|specified|provided|included|covered|listed)\s+in\s+the\s+"
    r"(knowledge base|passages?|context|sources?|provided)"
    r"|\bno\s+(information|details|mention)\s+(about|on|regarding|of|in the)\b",
    re.IGNORECASE,
)
_HEDGED_CLAIM = re.compile(
    r"\b(but|however|although|though|typically|usually|probably|likely|generally)\b", re.IGNORECASE
)


def tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def content_words(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 1]


def strip_citations(text: str) -> str:
    return _CITATION_GROUP.sub("", text).replace("  ", " ").replace(" .", ".").strip()


def find_citations(text: str) -> list[str]:
    """Cited ids in order of first use. Handles grouped forms such as [kb-001, kb-004]."""
    seen: list[str] = []
    for group in _CITATION_GROUP.findall(text):
        for cid in _CITATION_ID.findall(group):
            cid = cid.lower()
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
        # Protect the space after an abbreviation such as "Rs." so it does not end a sentence.
        block = _ABBREVIATIONS.sub(lambda m: m.group(0).rstrip() + "\x00", block)
        parts.extend(p.replace("\x00", " ").strip() for p in _SENTENCE_END.split(block) if p.strip())
    return [p for p in parts if len(content_words(p)) >= 2]


def is_abstention(text: str) -> bool:
    """True when the whole answer is a refusal.

    An answer that refuses and then goes on to make a claim is not a refusal: it must be short, must
    contain no number, and must not continue with a hedged claim ("but interns usually receive ...").
    """
    text = strip_citations(text.replace("\u2019", "'").replace("\u2018", "'"))
    if not _ABSTAIN.search(text):
        return False
    if len(text.split()) > 40 or len(re.findall(r"[.!?](?:\s|$)", text)) > 2:
        return False
    return not re.search(r"\d", text) and not _HEDGED_CLAIM.search(text)


def _stem(word: str) -> str:
    """Tiny suffix stripper: plural and -ing forms map to the same stem as the base word."""
    if word.endswith("ing") and len(word) > 5:
        return word[:-3]
    if word.endswith(("sses", "xes", "zes", "ches", "shes")) and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def stems(text: str) -> set[str]:
    return {_stem(w) for w in content_words(text)}


def support_ratio(sentence: str, source: str) -> float:
    """Share of the sentence's content words that also occur in the source."""
    words = stems(sentence)
    if not words:
        return 1.0
    return len(words & stems(source)) / len(words)
