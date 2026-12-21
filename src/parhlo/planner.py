"""Backward-planned, weightage-aware study scheduling.

Given an exam date, daily study minutes and per-topic mastery, the planner:

1. Reserves the final stretch before the exam for revision only.
2. Scores every topic by *marks at stake per hour* — syllabus weightage x
   mastery gap, adjusted for difficulty and learning time — so limited hours
   go where they buy the most marks.
3. Checks feasibility honestly: minutes required to reach exam-ready on every
   topic vs minutes actually available, and the extra minutes/day needed if
   the plan does not fit.
4. Allocates day-by-day study blocks (25-120 min) highest-priority first,
   then fills the revision reserve with short revision blocks ordered by
   weightage.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from .syllabus import Topic

# A topic counts as exam-ready at this mastery; required minutes scale with
# the gap below it, so already-mastered topics need only light revision.
TARGET_MASTERY = 0.95
# Revision of a mastered topic still costs this fraction of learning time.
REVISION_FRACTION = 0.15


@dataclass(frozen=True)
class PlanRequest:
    topics: tuple[Topic, ...]
    mastery: dict[str, float]  # topic_id -> 0..1 (missing = 0)
    start_date: date
    exam_date: date
    minutes_per_day: int = 240
    revision_reserve_fraction: float = 0.15
    rest_weekdays: tuple[int, ...] = ()  # 0=Mon .. 6=Sun, no study these days
    max_block_minutes: int = 120
    min_block_minutes: int = 25

    def __post_init__(self) -> None:
        if self.exam_date <= self.start_date:
            raise ValueError("exam_date must be after start_date")
        if self.minutes_per_day <= 0:
            raise ValueError("minutes_per_day must be positive")
        if not 0 <= self.revision_reserve_fraction < 0.9:
            raise ValueError("revision_reserve_fraction must be in [0, 0.9)")
        if not self.topics:
            raise ValueError("at least one topic is required")
        for tid, m in self.mastery.items():
            if not 0 <= m <= 1:
                raise ValueError(f"mastery for {tid!r} must be 0..1, got {m}")
        for wd in self.rest_weekdays:
            if not 0 <= wd <= 6:
                raise ValueError(f"rest weekday must be 0..6, got {wd}")


@dataclass
class Session:
    topic_id: str
    minutes: int
    kind: str  # "learn" | "revise"


@dataclass
class PlanDay:
    day: date
    phase: str  # "learn" | "revision" | "rest"
    sessions: list[Session] = field(default_factory=list)

    @property
    def total_minutes(self) -> int:
        return sum(s.minutes for s in self.sessions)


def priority_score(topic: Topic, mastery: float) -> float:
    """Marks-at-stake per hour: weightage x gap x difficulty / sqrt(hours).

    Higher = study earlier. Difficulty nudges hard topics earlier (they need
    more spaced repetitions); sqrt(hours) keeps very long topics from being
    starved entirely while still favouring quick wins.
    """
    gap = max(0.0, TARGET_MASTERY - mastery)
    difficulty_factor = 0.8 + 0.1 * topic.difficulty  # 0.9 .. 1.3
    return round(topic.weightage * gap * difficulty_factor / math.sqrt(topic.est_hours), 4)


def required_minutes(topic: Topic, mastery: float) -> int:
    """Minutes to bring a topic to exam-ready, plus a revision allowance."""
    gap_fraction = max(0.0, TARGET_MASTERY - mastery) / TARGET_MASTERY
    learn = topic.est_hours * 60 * gap_fraction
    revise = topic.est_hours * 60 * REVISION_FRACTION
    return int(math.ceil(learn + revise))


def _study_days(req: PlanRequest) -> tuple[list[date], list[date], list[date]]:
    """Split [start, exam) into learn days, revision days and rest days."""
    all_days = [req.start_date + timedelta(days=i)
                for i in range((req.exam_date - req.start_date).days)]
    rest = [d for d in all_days if d.weekday() in req.rest_weekdays]
    active = [d for d in all_days if d.weekday() not in req.rest_weekdays]
    reserve = int(round(len(active) * req.revision_reserve_fraction))
    if active and req.revision_reserve_fraction > 0:
        reserve = max(1, reserve)
    reserve = min(reserve, max(0, len(active) - 1)) if len(active) > 1 else 0
    learn = active[: len(active) - reserve] if reserve else active
    revision = active[len(active) - reserve:] if reserve else []
    return learn, revision, rest


def build_plan(req: PlanRequest) -> dict:
    mastery = {t.id: float(req.mastery.get(t.id, 0.0)) for t in req.topics}
    learn_days, revision_days, rest_days = _study_days(req)

    ranked = sorted(
        req.topics,
        key=lambda t: (-priority_score(t, mastery[t.id]), t.id),
    )
    needed = {t.id: required_minutes(t, mastery[t.id]) for t in req.topics}
    total_required = sum(needed.values())
    available_learn = len(learn_days) * req.minutes_per_day
    available_total = (len(learn_days) + len(revision_days)) * req.minutes_per_day
    feasible = total_required <= available_total
    shortfall = max(0, total_required - available_total)
    active_days = len(learn_days) + len(revision_days)
    extra_per_day = math.ceil(shortfall / active_days) if shortfall and active_days else 0

    # --- allocate learning blocks, highest priority first -----------------
    remaining = dict(needed)
    days: dict[date, PlanDay] = {}
    for d in rest_days:
        days[d] = PlanDay(day=d, phase="rest")
    for d in learn_days:
        plan_day = PlanDay(day=d, phase="learn")
        budget = req.minutes_per_day
        for topic in ranked:
            if budget < req.min_block_minutes:
                break
            if remaining[topic.id] <= 0:
                continue
            block = min(req.max_block_minutes, remaining[topic.id], budget)
            if block < req.min_block_minutes and remaining[topic.id] > block:
                continue  # avoid a sliver now; it fits whole on a later day
            plan_day.sessions.append(Session(topic.id, block, "learn"))
            remaining[topic.id] -= block
            budget -= block
        days[d] = plan_day

    # --- revision reserve: short blocks, highest weightage first ----------
    revision_ranked = sorted(req.topics, key=lambda t: (-t.weightage, t.id))
    revision_minutes = {
        t.id: int(math.ceil(t.est_hours * 60 * REVISION_FRACTION)) for t in req.topics
    }
    rev_remaining = dict(revision_minutes)
    for d in revision_days:
        plan_day = PlanDay(day=d, phase="revision")
        budget = req.minutes_per_day
        # Unfinished learning spills into the reserve before pure revision.
        for topic in ranked:
            if budget < req.min_block_minutes:
                break
            if remaining[topic.id] <= 0:
                continue
            block = min(req.max_block_minutes, remaining[topic.id], budget)
            plan_day.sessions.append(Session(topic.id, block, "learn"))
            remaining[topic.id] -= block
            budget -= block
        for topic in revision_ranked:
            if budget < req.min_block_minutes:
                break
            if rev_remaining[topic.id] <= 0:
                continue
            block = min(req.max_block_minutes, rev_remaining[topic.id], budget)
            plan_day.sessions.append(Session(topic.id, block, "revise"))
            rev_remaining[topic.id] -= block
            budget -= block
        days[d] = plan_day

    scheduled = {t.id: needed[t.id] - remaining[t.id] for t in req.topics}
    ordered_days = [days[d] for d in sorted(days)]
    topics_by_id = {t.id: t for t in req.topics}

    return {
        "start_date": req.start_date.isoformat(),
        "exam_date": req.exam_date.isoformat(),
        "days_until_exam": (req.exam_date - req.start_date).days,
        "minutes_per_day": req.minutes_per_day,
        "learn_days": len(learn_days),
        "revision_days": len(revision_days),
        "rest_days": len(rest_days),
        "feasibility": {
            "feasible": feasible,
            "required_minutes": total_required,
            "available_minutes": available_total,
            "available_learn_minutes": available_learn,
            "shortfall_minutes": shortfall,
            "extra_minutes_per_day_needed": extra_per_day,
            "coverage_pct": round(100 * min(1.0, available_total / total_required), 1)
            if total_required else 100.0,
        },
        "topic_priorities": [
            {
                "topic_id": t.id,
                "name": t.name,
                "subject": t.subject,
                "weightage_pct": t.weightage,
                "mastery": mastery[t.id],
                "priority_score": priority_score(t, mastery[t.id]),
                "required_minutes": needed[t.id],
                "scheduled_minutes": scheduled[t.id],
            }
            for t in ranked
        ],
        "days": [
            {
                "date": d.day.isoformat(),
                "phase": d.phase,
                "total_minutes": d.total_minutes,
                "sessions": [
                    {
                        "topic_id": s.topic_id,
                        "topic_name": topics_by_id[s.topic_id].name,
                        "subject": topics_by_id[s.topic_id].subject,
                        "minutes": s.minutes,
                        "kind": s.kind,
                    }
                    for s in d.sessions
                ],
            }
            for d in ordered_days
        ],
        "unscheduled_minutes": sum(remaining.values()),
    }
