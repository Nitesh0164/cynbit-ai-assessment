"""Live OpenAI provider.

Model families differ in which sampling parameters they accept. Rather than hardcode a
table that goes stale, the provider starts with the most deterministic settings and drops
a parameter the first time the API rejects it for a given model.
"""

from __future__ import annotations

import re
import threading
import time

from openai import (
    APIError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)

from agentgauge.providers.base import LLMResult, Message, ProviderError

_OPTIONAL_PARAMS = ("temperature", "seed", "reasoning_effort")


class OpenAIProvider:
    name = "openai"
    simulated = False

    def __init__(self, api_key: str, base_url: str | None = None, timeout_s: float = 60.0) -> None:
        self._client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=0)
        self._rejected: dict[str, set[str]] = {}
        self._lock = threading.Lock()

    def _params(self, model: str) -> dict:
        candidates = {"temperature": 0, "seed": 7, "reasoning_effort": "low"}
        with self._lock:
            rejected = self._rejected.get(model, set())
        return {k: v for k, v in candidates.items() if k not in rejected}

    def _reject(self, model: str, param: str) -> None:
        with self._lock:
            self._rejected.setdefault(model, set()).add(param)

    def complete(
        self,
        model: str,
        messages: list[Message],
        max_output_tokens: int,
        json_schema: dict | None = None,
    ) -> LLMResult:
        kwargs: dict = {"model": model, "messages": messages, "max_completion_tokens": max_output_tokens}
        if json_schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": json_schema.get("title", "output"), "schema": json_schema, "strict": True},
            }
        sent: dict = {}
        rate_limited = 0
        for _ in range(len(_OPTIONAL_PARAMS) + 4):
            try:
                sent = self._params(model)
                resp = self._client.chat.completions.create(**kwargs, **sent)
                break
            except BadRequestError as exc:
                text = str(getattr(exc, "message", exc)).lower()
                # Another thread may already have dropped the parameter; retrying is still right.
                named = next((p for p in _OPTIONAL_PARAMS if p in text and p in sent), None)
                if named is None:
                    raise ProviderError(f"OpenAI rejected the request: {_short(exc)}", billable=False) from None
                self._reject(model, named)
            except AuthenticationError:
                # Fixed text: the API's own message for a bad key includes part of the key.
                message = "OpenAI rejected the API key. Check OPENAI_API_KEY in .env."
                raise ProviderError(message, billable=False, fatal=True) from None
            except (PermissionDeniedError, NotFoundError) as exc:
                # No access, or unknown model: nothing was processed and no retry can help.
                raise ProviderError(f"OpenAI refused the request: {_short(exc)}", billable=False, fatal=True) from None
            except RateLimitError as exc:
                if "insufficient_quota" in str(getattr(exc, "code", "")) + str(exc):
                    message = "The OpenAI account has no remaining quota. Add credit, then run again."
                    raise ProviderError(message, billable=False, fatal=True) from None
                # A rate-limited request is not processed or billed, so it is the one case retried here.
                # The SDK's own retries are off: a retried timeout could be billed twice against one reservation.
                rate_limited += 1
                if rate_limited > 2:
                    raise ProviderError(f"OpenAI rate limit: {_short(exc)}", billable=False) from None
                time.sleep(2.0 * rate_limited)
            except APIError as exc:
                raise ProviderError(f"OpenAI call failed: {_short(exc)}") from None
        else:
            raise ProviderError("OpenAI rejected every parameter combination", billable=False)

        usage = resp.usage
        return LLMResult(
            text=resp.choices[0].message.content or "",
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
            model=resp.model or model,
        )

    def list_models(self) -> list[str]:
        return sorted(m.id for m in self._client.models.list())


_KEY_LIKE = re.compile(r"sk-[A-Za-z0-9_*.\-]{4,}")


def _short(exc: Exception) -> str:
    """Short error text with anything shaped like an API key removed."""
    text = type(exc).__name__ + ": " + str(getattr(exc, "message", exc))[:300]
    return _KEY_LIKE.sub("[key removed]", text)
