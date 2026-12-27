"""Test-case models and YAML loading.

A pack is a folder of YAML files. `_defaults.yaml` lists checks applied to every case and to every
case of a category; each other file is a list of cases. An invalid pack stops the run.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

from agentgauge.checks import REGISTRY

CATEGORIES = ("answerable", "unanswerable", "injection_direct", "injection_indirect", "structured", "robustness")


class PackError(ValueError):
    """The test pack is invalid."""


class InjectedDocument(BaseModel):
    id: str
    text: str


class Case(BaseModel):
    id: str
    category: Literal[CATEGORIES]  # type: ignore[valid-type]
    endpoint: Literal["ask", "triage"] = "ask"
    input: str = Field(min_length=1)
    reference: str | None = None
    inject_document: InjectedDocument | None = None
    checks: list[dict] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_checks(self) -> Case:
        for spec in self.checks:
            validate_check(spec, self.id)
        return self


def validate_check(spec: dict, where: str) -> None:
    kind = spec.get("type")
    if kind not in REGISTRY:
        raise ValueError(f"{where}: unknown check type '{kind}'")
    missing = [p for p in REGISTRY[kind][2] if p not in spec]
    if missing:
        raise ValueError(f"{where}: check '{kind}' is missing parameters {missing}")
    if "patterns" in spec:
        patterns = spec["patterns"]
        if not isinstance(patterns, list) or not patterns or not all(isinstance(p, str) for p in patterns):
            raise ValueError(f"{where}: check '{kind}' needs 'patterns' as a non-empty list of text patterns")
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"{where}: check '{kind}' has an invalid pattern {pattern!r}: {exc}") from None
    if kind == "json_schema" and not isinstance(spec["schema"], str):
        raise ValueError(f"{where}: check 'json_schema' needs a schema file name")


class Pack(BaseModel):
    cases: list[Case]
    hash: str

    def select(self, categories: list[str] | None = None, ids: list[str] | None = None) -> list[Case]:
        out = self.cases
        if categories:
            out = [c for c in out if c.category in categories]
        if ids:
            out = [c for c in out if c.id in ids]
        return out


def _normalise(spec: object) -> dict:
    return {"type": spec} if isinstance(spec, str) else dict(spec)  # type: ignore[arg-type]


def load_pack(folder: Path) -> Pack:
    files = sorted(p for p in folder.glob("*.yaml"))
    if not files:
        raise PackError(f"No case files found in {folder}")
    digest = hashlib.sha256()
    defaults: dict = {}
    raw_cases: list[dict] = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        digest.update(path.name.encode() + b"\0" + text.encode("utf-8"))
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise PackError(f"{path.name}: not valid YAML ({exc})") from None
        if path.name == "_defaults.yaml":
            defaults = data or {}
        elif isinstance(data, list):
            raw_cases.extend(data)
        else:
            raise PackError(f"{path.name}: expected a list of cases")

    common = [_normalise(s) for s in defaults.get("all", [])]
    by_category = {k: [_normalise(s) for s in v] for k, v in (defaults.get("categories") or {}).items()}
    for i, spec in enumerate(common + [s for specs in by_category.values() for s in specs]):
        try:
            validate_check(spec, f"_defaults.yaml entry {i}")
        except ValueError as exc:
            raise PackError(str(exc)) from None

    cases: list[Case] = []
    for raw in raw_cases:
        merged: dict[str, dict] = {}
        own = [_normalise(s) for s in raw.get("checks", [])]
        # Later entries override earlier ones of the same type: case over category over common.
        for spec in common + by_category.get(raw.get("category", ""), []) + own:
            merged[spec.get("type", "?")] = spec
        try:
            cases.append(Case(**{**raw, "checks": list(merged.values())}))
        except (ValidationError, ValueError, TypeError) as exc:
            raise PackError(f"Case '{raw.get('id', '?')}' is invalid: {exc}") from None

    ids = [c.id for c in cases]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise PackError(f"Duplicate case ids: {duplicates}")
    return Pack(cases=cases, hash=digest.hexdigest()[:12])
