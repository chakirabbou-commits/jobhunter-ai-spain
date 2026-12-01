"""Agent 10 — APPLICATION MANAGER (déterministe, sans capacité d'envoi)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.agents.base import AgentContext, BaseAgent
from app.agents import prompts
from app.db.models import AgentName
from app.schemas.agents import (
    ApplicationManagerOutput,
    ApplicationStats,
    FollowUpDraft,
)


class ApplicationManagerAgent(BaseAgent):
    name = AgentName.APPLICATION_MANAGER
    task = "application_manager"
    system_prompt = prompts.APPLICATION_MANAGER

    async def run(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        applications: list[dict[str, Any]] = payload.get("applications", [])
        follow_up_days = (
            int(payload["follow_up_days"])
            if payload.get("follow_up_days") is not None
            else 10
        )
        now = _parse_dt(payload.get("now")) or datetime.now(timezone.utc)

        sent = [a for a in applications if a.get("status") not in (None, "draft", "ready")]
        responded = [a for a in sent if a.get("responded_at")]

        response_days: list[float] = []
        for app in responded:
            applied = _parse_dt(app.get("applied_at"))
            replied = _parse_dt(app.get("responded_at"))
            if applied and replied and replied >= applied:
                response_days.append((replied - applied).total_seconds() / 86400)

        stats = ApplicationStats(
            total=len(applications),
            sent=len(sent),
            responded=len(responded),
            response_rate=round(len(responded) / len(sent), 3) if sent else 0.0,
            avg_response_days=round(sum(response_days) / len(response_days), 1) if response_days else None,
            by_sector=_group(sent, "sector"),
            by_city=_group(sent, "city"),
        )

        follow_ups: list[FollowUpDraft] = []
        alerts: list[str] = []
        for app in sent:
            if app.get("responded_at"):
                continue
            applied = _parse_dt(app.get("applied_at"))
            if not applied:
                continue
            days = (now - applied).days
            if days >= follow_up_days:
                follow_ups.append(
                    FollowUpDraft(
                        application_id=str(app.get("id")),
                        company=str(app.get("company") or ""),
                        job_title=str(app.get("job_title") or ""),
                        days_since=days,
                        draft_subject=f"Suivi de candidature — {app.get('job_title')}",
                        draft_body=_draft_follow_up(app, days),
                    )
                )
            if float(app.get("score") or 0) >= 80:
                alerts.append(
                    f"Candidature à fort score ({app.get('score')}) sans réponse : "
                    f"{app.get('company')} — {app.get('job_title')} (J+{days})"
                )

        output = ApplicationManagerOutput(
            follow_ups_due=follow_ups, stats=stats, alerts=alerts
        )
        return output.model_dump(mode="json")


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _group(items: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(key) or "non précisé")
        counts[value] = counts.get(value, 0) + 1
    return [{"value": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]


def _draft_follow_up(app: dict[str, Any], days: int) -> str:
    company = app.get("company") or "votre entreprise"
    title = app.get("job_title") or "le poste"
    return (
        f"Bonjour,\n\n"
        f"Je me permets de revenir vers vous concernant ma candidature au poste de {title} "
        f"au sein de {company}, envoyée il y a {days} jours.\n\n"
        f"Je reste disponible pour tout complément d'information ou pour un entretien.\n\n"
        f"Cordialement,"
    )
