"""Judge interface. A judge decides whether text is supported by source passages.

Judges are model-based or heuristic and can be wrong. Their agreement with human labels is
measured by the calibration experiment and shown wherever their scores appear.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SentenceVerdict:
    sentence: str
    supported: bool
    reason: str


class Judge(Protocol):
    id: str

    def grounded(
        self, sentences: list[str], passages: list[str], run_id: str | None = None
    ) -> list[SentenceVerdict]: ...

    def correct(self, question: str, reference: str, answer: str, run_id: str | None = None) -> tuple[str, str]:
        """Return (verdict, reason) where verdict is 'correct', 'partial' or 'incorrect'."""
        ...


class JudgeError(RuntimeError):
    """The judge could not produce a usable verdict."""
