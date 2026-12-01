"""Interface du fournisseur LLM.

Deux implémentations :
- `DeepSeekProvider` : appels réels (production) ;
- `MockProvider` : heuristiques déterministes (tests, CI, démo hors ligne).

Les agents ne connaissent que cette interface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResult:
    data: dict[str, Any]
    provider: str = "mock"
    model: str = "mock"
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    raw: str | None = None
    cached: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


class LLMProvider(ABC):
    name: str = "base"
    model: str = "base"

    @abstractmethod
    async def complete_json(
        self,
        *,
        task: str,
        system: str,
        payload: dict[str, Any],
        output_model: type[T],
    ) -> LLMResult:
        """Retourne un objet validé par `output_model`."""

    @abstractmethod
    async def complete_text(self, *, task: str, system: str, payload: dict[str, Any]) -> LLMResult:
        """Retourne du texte libre (usage rare : résumés, explications)."""
