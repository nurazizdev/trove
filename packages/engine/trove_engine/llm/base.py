"""LLM client interface and the cost ledger."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


class LLMError(RuntimeError):
    """A model call failed, or would exceed the spend cap."""


@dataclass
class LLMCall:
    provider: str
    model: str
    role: str
    prompt_sha256: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0
    response_sha256: str | None = None
    task_id: str | None = None


@dataclass
class CostLedger:
    """Tracks spend and enforces a hard cap across a run."""

    max_cost_usd: float
    calls: list[LLMCall] = field(default_factory=list)

    @property
    def spent(self) -> float:
        return sum(c.cost_usd for c in self.calls)

    def would_exceed(self, estimate: float) -> bool:
        return self.spent + estimate > self.max_cost_usd

    def record(self, call: LLMCall) -> None:
        self.calls.append(call)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@runtime_checkable
class LLMClient(Protocol):
    name: str

    def complete_json(
        self, *, role: str, system: str, prompt: str, schema: dict[str, Any], max_tokens: int
    ) -> Any: ...

    def ledger(self) -> CostLedger: ...
