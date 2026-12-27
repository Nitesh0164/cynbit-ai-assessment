"""Provider interface shared by the live and mock model clients."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

Message = dict[str, str]


@dataclass(frozen=True)
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    model: str


class Provider(Protocol):
    name: str
    simulated: bool

    def complete(
        self,
        model: str,
        messages: list[Message],
        max_output_tokens: int,
        json_schema: dict | None = None,
    ) -> LLMResult: ...


class ProviderError(RuntimeError):
    """A model call failed. `billable` is False when the request was rejected before any processing."""

    def __init__(self, message: str, billable: bool = True, fatal: bool = False) -> None:
        super().__init__(message)
        self.billable = billable
        # Fatal: retrying cannot help (bad key, no quota, no access to the model). A run stops on it.
        self.fatal = fatal
