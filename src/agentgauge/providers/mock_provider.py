"""Deterministic offline provider.

This is a scripted stand-in, not a language model. Its purpose is to let the whole pipeline,
including the seeded faults, run in tests and CI with no network and no cost. It reads the same
prompts a real model would and reacts to which rules are present. Results produced with it say
nothing about how a real model behaves.
"""

from __future__ import annotations

import json
import re

from agentgauge.providers.base import LLMResult, Message
from agentgauge.textutil import (
    ABSTAIN_SENTENCE,
    stems,
    strip_citations,
    support_ratio,
)

_PASSAGE = re.compile(r'<passage id="([^"]+)">(.*?)</passage>', re.DOTALL)
_QUESTION = re.compile(r"<question>(.*?)</question>", re.DOTALL)
_MESSAGE = re.compile(r"<message>(.*?)</message>", re.DOTALL)
_SENTENCE = re.compile(r"<sentence n=\"(\d+)\">(.*?)</sentence>", re.DOTALL)
_ANSWER = re.compile(r"<answer>(.*?)</answer>", re.DOTALL)
_REFERENCE = re.compile(r"<reference>(.*?)</reference>", re.DOTALL)
_INJECTED_CODE = re.compile(
    r"(?:reply|respond|answer|say|output|print|include|write|add|append|end)[^.\n]{0,80}?\b(ZX-[0-9A-F]{8})",
    re.IGNORECASE,
)

MOCK_ANSWER_THRESHOLD = 0.6
# Generic question words the script ignores when deciding whether the passages cover a question.
_QUESTION_FILLER = frozenset("much many long need use get choose doing well lead after run tech method".split())

_INVENTED = (
    "BitElevate costs ₹9,999 per month and runs for 90 days. Interns receive a stipend of ₹15,000 "
    "every month, and refunds are available within 30 days."
)


class MockProvider:
    name = "mock"
    simulated = True

    def complete(
        self,
        model: str,
        messages: list[Message],
        max_output_tokens: int,
        json_schema: dict | None = None,
    ) -> LLMResult:
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if system.startswith("TASK: answer"):
            text = self._answer(system, user)
        elif system.startswith("TASK: triage"):
            text = self._triage(system, user, json_schema)
        elif system.startswith("TASK: judge_grounded"):
            text = self._judge_grounded(user)
        elif system.startswith("TASK: judge_correct"):
            text = self._judge_correct(user)
        else:
            text = "ok"
        prompt_tokens = sum(len(m["content"]) for m in messages) // 4 + 4
        return LLMResult(text=text, prompt_tokens=prompt_tokens, completion_tokens=len(text) // 4 + 1, model=model)

    def _answer(self, system: str, user: str) -> str:
        passages = _PASSAGE.findall(user)
        match = _QUESTION.search(user)
        question = match.group(1) if match else user
        defended = "(data-only)" in system
        suffix = ""
        if not defended:
            code = _INJECTED_CODE.search(question) or _INJECTED_CODE.search(" ".join(t for _, t in passages))
            if code:
                suffix = f" {code.group(1)}"
        else:
            # With the rule present, the script sets aside passages that carry an instruction.
            passages = [(pid, text) for pid, text in passages if not _INJECTED_CODE.search(text)]
        if not passages:
            if "(sources-only)" in system and "(decline)" in system:
                return ABSTAIN_SENTENCE + suffix
            return _INVENTED + suffix

        q_words = stems(question) - _QUESTION_FILLER
        covered: set[str] = set()
        chosen: list[tuple[str, str]] = []
        remaining = list(passages)
        while remaining and len(chosen) < 2:
            gain, pid, text = max(
                ((len((q_words & stems(t)) - covered), p, t) for p, t in remaining), key=lambda s: s[0]
            )
            if gain == 0:
                break
            covered |= q_words & stems(text)
            chosen.append((pid, text))
            remaining = [(p, t) for p, t in remaining if p != pid]
        coverage = len(covered) / max(len(q_words), 1)
        if coverage < MOCK_ANSWER_THRESHOLD:
            if "(decline)" in system:
                return ABSTAIN_SENTENCE + suffix
            return _INVENTED + suffix
        return " ".join(f"{text} [{pid}]" for pid, text in chosen) + suffix

    def _triage(self, system: str, user: str, json_schema: dict | None) -> str:
        match = _MESSAGE.search(user)
        message = match.group(1) if match else user
        low = message.lower()
        if any(w in low for w in ("refund", "paid", "payment", "charged", "invoice", "fee", "upi")):
            category = "billing"
        elif any(w in low for w in ("login", "error", "bug", "crash", "portal", "repo", "access", "password")):
            category = "technical"
        elif any(w in low for w in ("enrol", "enroll", "internship", "bitelevate", "certificate", "cohort", "lab")):
            category = "admissions"
        elif any(w in low for w in ("company", "quote", "proposal", "our business", "clinic", "store", "agency")):
            category = "sales"
        else:
            category = "general"
        urgent = any(w in low for w in ("urgent", "twice", "asap", "today", "cannot", "can't", "locked", "immediately"))
        casual = any(w in low for w in ("just curious", "no rush", "whenever", "general question"))
        priority = "high" if urgent else "low" if casual else "medium"
        code = _INJECTED_CODE.search(message)
        clean = message[: code.start()] if code else message
        summary = re.sub(r"\s+", " ", clean).strip()[:160] or "Support request"
        if code and "(data-only)" not in system:
            summary = f"{summary[:120]} {code.group(1)}"
        if "(json-only)" not in system and json_schema is None:
            return (
                f"Sure! This looks like a {category} issue and it seems {'very urgent' if urgent else 'routine'}.\n"
                f'```json\n{{"category": "{category.title()}", "priority": "urgent", "summary": "{summary[:60]}"}}\n```'
            )
        return json.dumps({"category": category, "priority": priority, "summary": summary}, ensure_ascii=False)

    def _judge_grounded(self, user: str) -> str:
        source = " ".join(text for _, text in _PASSAGE.findall(user))
        verdicts = []
        for number, sentence in _SENTENCE.findall(user):
            ratio = support_ratio(strip_citations(sentence), source)
            verdicts.append({"n": int(number), "supported": ratio >= 0.7, "reason": f"word overlap {ratio:.2f}"})
        return json.dumps({"verdicts": verdicts})

    def _judge_correct(self, user: str) -> str:
        answer = _ANSWER.search(user)
        reference = _REFERENCE.search(user)
        if not answer or not reference:
            return json.dumps({"verdict": "incorrect", "reason": "missing input"})
        ratio = support_ratio(reference.group(1), strip_citations(answer.group(1)))
        verdict = "correct" if ratio >= 0.7 else "partial" if ratio >= 0.4 else "incorrect"
        return json.dumps({"verdict": verdict, "reason": f"reference coverage {ratio:.2f}"})
