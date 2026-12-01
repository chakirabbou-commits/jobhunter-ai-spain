"""Tests du budget LLM (garde-fous)."""

from __future__ import annotations

from app.llm.budget import RunBudget


def test_zero_cost_budget_does_not_block() -> None:
    budget = RunBudget(max_tokens=1000, max_cost_usd=0)
    budget.ensure_capacity()
    assert budget.cost_usd == 0


def test_token_limit_is_enforced() -> None:
    budget = RunBudget(max_tokens=10, max_cost_usd=0)
    budget.tokens_in = 10
    try:
        budget.ensure_capacity()
    except Exception as exc:  # noqa: BLE001
        assert "tokens" in str(exc).lower()
    else:  # pragma: no cover
        raise AssertionError("La limite de tokens aurait dû lever une erreur")