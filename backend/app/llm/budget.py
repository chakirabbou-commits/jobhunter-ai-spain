"""Contrôle des coûts et des tokens par run.

Deux garde-fous :
- tokens cumulés par run (`DEEPSEEK_MAX_TOKENS_PER_RUN`) ;
- budget estimé en USD par run (dérivé du budget mensuel).
"""

from __future__ import annotations

from app.core.config import settings
from app.core.errors import BudgetExceededError
from app.llm.provider import LLMResult


class RunBudget:
    def __init__(
        self,
        max_tokens: int | None = None,
        max_cost_usd: float | None = None,
    ) -> None:
        is_tokenharbor = settings.llm_provider == "tokenharbor"
        default_tokens = (
            settings.tokenharbor_max_tokens_per_run
            if is_tokenharbor
            else settings.deepseek_max_tokens_per_run
        )
        default_budget = (
            settings.tokenharbor_monthly_budget_usd
            if is_tokenharbor
            else settings.deepseek_monthly_budget_usd
        )
        self.max_tokens = max_tokens or default_tokens
        self.max_cost_usd = max_cost_usd or default_budget
        self.tokens_in = 0
        self.tokens_out = 0
        self.cost_usd = 0.0
        self.calls = 0

    @property
    def total_tokens(self) -> int:
        return self.tokens_in + self.tokens_out

    def ensure_capacity(self) -> None:
        if self.max_tokens and self.total_tokens >= self.max_tokens:
            raise BudgetExceededError(
                f"Limite de tokens atteinte pour ce run ({self.total_tokens}/{self.max_tokens})."
            )
        if self.max_cost_usd and self.cost_usd >= self.max_cost_usd:
            raise BudgetExceededError(
                f"Budget de run atteint ({self.cost_usd:.4f}/{self.max_cost_usd:.2f} USD)."
            )

    def record(self, result: LLMResult) -> None:
        self.tokens_in += result.tokens_in
        self.tokens_out += result.tokens_out
        self.cost_usd += result.cost_usd
        self.calls += 1

    def summary(self) -> dict[str, float | int]:
        return {
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "total_tokens": self.total_tokens,
            "cost_usd": round(self.cost_usd, 6),
            "llm_calls": self.calls,
        }
