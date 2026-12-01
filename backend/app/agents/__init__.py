"""Registre des 10 agents."""

from __future__ import annotations

from app.agents.application_manager import ApplicationManagerAgent
from app.agents.ats_evaluator import AtsEvaluatorAgent
from app.agents.company_hunter import CompanyHunterAgent
from app.agents.cover_letter import CoverLetterAgent
from app.agents.cv_analyst import CvAnalystAgent
from app.agents.cv_optimizer import CvOptimizerAgent
from app.agents.job_hunter import JobHunterAgent
from app.agents.job_matcher import JobMatcherAgent
from app.agents.profile_manager import ProfileManagerAgent
from app.agents.quality_controller import QualityControllerAgent

AGENTS = {
    "cv_analyst": CvAnalystAgent,
    "profile_manager": ProfileManagerAgent,
    "company_hunter": CompanyHunterAgent,
    "job_hunter": JobHunterAgent,
    "job_matcher": JobMatcherAgent,
    "cv_optimizer": CvOptimizerAgent,
    "ats_evaluator": AtsEvaluatorAgent,
    "cover_letter": CoverLetterAgent,
    "quality_controller": QualityControllerAgent,
    "application_manager": ApplicationManagerAgent,
}

__all__ = [
    "AGENTS",
    "ApplicationManagerAgent",
    "AtsEvaluatorAgent",
    "CompanyHunterAgent",
    "CoverLetterAgent",
    "CvAnalystAgent",
    "CvOptimizerAgent",
    "JobHunterAgent",
    "JobMatcherAgent",
    "ProfileManagerAgent",
    "QualityControllerAgent",
]
