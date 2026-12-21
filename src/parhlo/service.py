"""Service layer shared by API, CLI and dashboard (plain dicts in/out)."""
from __future__ import annotations

from datetime import date

from .diagnostics import MockResult, diagnose
from .memory import ReviewState, review, state_to_dict
from .planner import PlanRequest, build_plan
from .syllabus import Topic, get_curriculum, list_curricula


def resolve_topics(curriculum_key: str | None,
                   custom_topics: list[Topic] | None) -> tuple[tuple[Topic, ...], float]:
    """Return (topics, total_marks) from custom topics or a built-in curriculum."""
    if custom_topics:
        return tuple(custom_topics), 100.0
    curriculum = get_curriculum(curriculum_key or "mdcat")
    return curriculum.topics, curriculum.total_marks


def curricula() -> dict:
    return {"curricula": list_curricula()}


def make_plan(*, curriculum_key: str | None = "mdcat",
              custom_topics: list[Topic] | None = None,
              mastery: dict[str, float] | None = None,
              start_date: date | None = None,
              exam_date: date,
              minutes_per_day: int = 240,
              revision_reserve_fraction: float = 0.15,
              rest_weekdays: tuple[int, ...] = ()) -> dict:
    topics, total_marks = resolve_topics(curriculum_key, custom_topics)
    plan = build_plan(PlanRequest(
        topics=topics,
        mastery=mastery or {},
        start_date=start_date or date.today(),
        exam_date=exam_date,
        minutes_per_day=minutes_per_day,
        revision_reserve_fraction=revision_reserve_fraction,
        rest_weekdays=rest_weekdays,
    ))
    plan["curriculum"] = None if custom_topics else (curriculum_key or "mdcat")
    plan["total_marks"] = total_marks
    return plan


def apply_review(state: ReviewState, quality: int, on: date | None = None) -> dict:
    on = on or date.today()
    new_state = review(state, quality, on)
    return {"previous": state_to_dict(state, on), "next": state_to_dict(new_state, on)}


def run_diagnosis(*, curriculum_key: str | None = "mdcat",
                  custom_topics: list[Topic] | None = None,
                  total_marks: float | None = None,
                  prior_mastery: dict[str, float] | None = None,
                  results: list[MockResult]) -> dict:
    topics, default_marks = resolve_topics(curriculum_key, custom_topics)
    return diagnose(topics, prior_mastery or {}, results,
                    total_marks if total_marks is not None else default_marks)
