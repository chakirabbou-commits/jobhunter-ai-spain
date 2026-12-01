"""Cohérence du registre d'agents et des prompts."""

from __future__ import annotations

from pathlib import Path

from app.agents import AGENTS, prompts
from app.db.models import AgentName

EXPECTED = [
    "cv_analyst",
    "profile_manager",
    "company_hunter",
    "job_hunter",
    "job_matcher",
    "cv_optimizer",
    "ats_evaluator",
    "cover_letter",
    "quality_controller",
    "application_manager",
]


def test_exactly_ten_agents_registered() -> None:
    assert list(AGENTS) == EXPECTED
    assert {agent.value for agent in AgentName} == set(EXPECTED)


def test_every_agent_has_prompt_and_enum() -> None:
    for key, agent_class in AGENTS.items():
        agent = agent_class()
        assert agent.name.value == key
        assert agent.task
        assert agent.system_prompt and len(agent.system_prompt) > 200
        assert getattr(prompts, key.upper()) == agent.system_prompt


def test_prompts_contain_anti_hallucination_rules() -> None:
    for key in EXPECTED:
        prompt = getattr(prompts, key.upper())
        assert "N'invente jamais" in prompt or "RÈGLES ABSOLUES" in prompt


def test_agents_documentation_exists() -> None:
    doc = Path(__file__).resolve().parents[2] / "docs" / "02-agents.md"
    assert doc.exists()
    content = doc.read_text(encoding="utf-8").lower()
    for key in EXPECTED:
        assert key.replace("_", " ") in content or key in content