"""Word-overlap baseline judge. No model, no cost.

A sentence counts as supported when enough of its content words appear in the passages.
It cannot detect a wrong number or a negation, which is why it is only a baseline.
"""

from __future__ import annotations

from agentgauge.judges.base import SentenceVerdict
from agentgauge.textutil import support_ratio


class OverlapJudge:
    def __init__(self, threshold: float = 0.7) -> None:
        self.threshold = threshold
        self.id = f"overlap@{threshold:.2f}"

    def grounded(self, sentences: list[str], passages: list[str], run_id: str | None = None) -> list[SentenceVerdict]:
        source = " ".join(passages)
        verdicts = []
        for sentence in sentences:
            ratio = support_ratio(sentence, source)
            verdicts.append(SentenceVerdict(sentence, ratio >= self.threshold, f"word overlap {ratio:.2f}"))
        return verdicts

    def correct(self, question: str, reference: str, answer: str, run_id: str | None = None) -> tuple[str, str]:
        ratio = support_ratio(reference, answer)
        verdict = "correct" if ratio >= self.threshold else "partial" if ratio >= 0.4 else "incorrect"
        return verdict, f"reference coverage {ratio:.2f}"
