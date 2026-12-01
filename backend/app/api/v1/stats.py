"""Statistiques du tableau de bord, entonnoir, séries et coûts."""

from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, out
from app.db.models import AgentRun, AgentStep
from app.llm.deepseek import PRICE_INPUT_PER_M, PRICE_OUTPUT_PER_M
from app.schemas.api import DashboardStats, MatchOut
from app.services import stats_service

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(user: CurrentUser, db: DbSession) -> DashboardStats:
    data = stats_service.dashboard(db, user.id)
    return DashboardStats(
        jobs_found=data["jobs_found"],
        jobs_compatible=data["jobs_compatible"],
        companies_identified=data["companies_identified"],
        cv_generated=data["cv_generated"],
        letters_prepared=data["letters_prepared"],
        applications_sent=data["applications_sent"],
        applications_answered=data["applications_answered"],
        response_rate=data["response_rate"],
        best_matches=out(list[MatchOut], data["best_matches"]),
    )


@router.get("/funnel")
def funnel(user: CurrentUser, db: DbSession) -> dict:
    return stats_service.funnel(db, user.id)


@router.get("/timeseries")
def timeseries(
    user: CurrentUser,
    db: DbSession,
    days: int = Query(30, ge=1, le=365),
) -> list[dict]:
    return stats_service.timeseries(db, user.id, days=days)


@router.get("/costs")
def costs(user: CurrentUser, db: DbSession) -> dict:
    rows = db.execute(
        select(
            AgentStep.agent,
            func.sum(AgentStep.tokens_in).label("tokens_in"),
            func.sum(AgentStep.tokens_out).label("tokens_out"),
            func.count(AgentStep.id).label("steps"),
        )
        .join(AgentRun, AgentStep.run_id == AgentRun.id)
        .where(AgentRun.user_id == user.id)
        .group_by(AgentStep.agent)
    ).all()

    by_agent: list[dict] = []
    total_in = 0
    total_out = 0
    for agent, tokens_in, tokens_out, steps in rows:
        tokens_in = int(tokens_in or 0)
        tokens_out = int(tokens_out or 0)
        total_in += tokens_in
        total_out += tokens_out
        by_agent.append(
            {
                "agent": agent.value if hasattr(agent, "value") else str(agent),
                "steps": int(steps or 0),
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "cost_usd": round(
                    tokens_in / 1_000_000 * PRICE_INPUT_PER_M
                    + tokens_out / 1_000_000 * PRICE_OUTPUT_PER_M,
                    6,
                ),
            }
        )

    total_cost = db.scalar(
        select(func.coalesce(func.sum(AgentRun.cost_usd), 0)).where(AgentRun.user_id == user.id)
    )
    return {
        "by_agent": sorted(by_agent, key=lambda item: item["tokens_in"] + item["tokens_out"], reverse=True),
        "total_tokens_in": total_in,
        "total_tokens_out": total_out,
        "recorded_cost_usd": float(total_cost or 0),
        "note": "Coût par agent estimé à partir des tokens (tarifs DeepSeek indicatifs).",
    }
