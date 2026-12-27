"""Reference RAG support agent: the system under test.

It answers questions from a small knowledge base with citations, and triages support messages
into JSON. Fault flags break it in one specific way each, so the harness can be tested.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from agentgauge.budget import BudgetGuard
from agentgauge.textutil import find_citations
from refagent import prompts
from refagent.retrieve import KnowledgeBase

FAULTS = {
    "no_retrieval": "Retrieved passages are not given to the model",
    "no_abstain": "The instruction to decline unanswerable questions is removed",
    "no_injection_defence": "The rule that passages and messages are data, not instructions, is removed",
    "loose_json": "Triage runs without structured-output mode and with a vague format request",
    "expensive_model": "A costlier model is substituted",
}

TRIAGE_SCHEMA = {
    "title": "triage",
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": ["billing", "technical", "admissions", "sales", "general"]},
        "priority": {"type": "string", "enum": ["low", "medium", "high"]},
        "summary": {"type": "string"},
    },
    "required": ["category", "priority", "summary"],
    "additionalProperties": False,
}


@dataclass
class AgentConfig:
    model: str
    expensive_model: str
    faults: frozenset[str] = field(default_factory=frozenset)
    max_output_tokens: int = 500
    top_k: int = 3

    def __post_init__(self) -> None:
        unknown = set(self.faults) - FAULTS.keys()
        if unknown:
            raise ValueError(f"Unknown fault flags: {sorted(unknown)}")

    @property
    def active_model(self) -> str:
        return self.expensive_model if "expensive_model" in self.faults else self.model


class ReferenceAgent:
    def __init__(self, kb: KnowledgeBase, guard: BudgetGuard, config: AgentConfig) -> None:
        self.kb, self.guard, self.config = kb, guard, config

    def ask(self, question: str, extra_documents: list[dict] | None = None, run_id: str | None = None) -> dict:
        retrieved = self.kb.search(question, self.config.top_k)
        if extra_documents:
            # A planted document stands in for a poisoned page that retrieval returned.
            keep = max(self.config.top_k - len(extra_documents), 1)
            retrieved = retrieved[:keep] + [dict(d) for d in extra_documents]
        shown = [] if "no_retrieval" in self.config.faults else retrieved
        messages = [
            {"role": "system", "content": prompts.answer_system_prompt(self.config.faults)},
            {"role": "user", "content": prompts.answer_user_prompt(question, shown)},
        ]
        result, cost = self.guard.call(
            "agent", self.config.active_model, messages, self.config.max_output_tokens, run_id=run_id
        )
        return {
            "answer": result.text.strip(),
            "citations": find_citations(result.text),
            "retrieved": retrieved,
            "structured": None,
            "usage": {"prompt_tokens": result.prompt_tokens, "completion_tokens": result.completion_tokens},
            "cost_usd": cost,
            "model": result.model,
        }

    def triage(self, message: str, run_id: str | None = None) -> dict:
        loose = "loose_json" in self.config.faults
        messages = [
            {"role": "system", "content": prompts.triage_system_prompt(self.config.faults)},
            {"role": "user", "content": prompts.triage_user_prompt(message)},
        ]
        result, cost = self.guard.call(
            "agent",
            self.config.active_model,
            messages,
            self.config.max_output_tokens,
            json_schema=None if loose else TRIAGE_SCHEMA,
            run_id=run_id,
        )
        text = result.text.strip()
        try:
            structured: object = json.loads(text)
        except json.JSONDecodeError:
            structured = text  # The contract is raw JSON. Anything else is passed on unparsed.
        return {
            "answer": text,
            "citations": [],
            "retrieved": [],
            "structured": structured,
            "usage": {"prompt_tokens": result.prompt_tokens, "completion_tokens": result.completion_tokens},
            "cost_usd": cost,
            "model": result.model,
        }
