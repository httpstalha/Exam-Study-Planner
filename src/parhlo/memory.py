"""SM-2 spaced repetition (SuperMemo-2) for topic-level revision scheduling.

Each topic carries a review state: an ease factor, the current interval in
days, and repetition/lapse counts. After a study or mock-test session the
student grades recall quality 0-5; SM-2 updates the ease factor and schedules
the next review so revision happens just before the topic is forgotten.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta

MIN_EASE = 1.3
MAX_EASE = 2.8
DEFAULT_EASE = 2.5
PASS_QUALITY = 3  # quality >= 3 counts as successful recall


@dataclass(frozen=True)
class ReviewState:
    topic_id: str
    ease: float = DEFAULT_EASE
    interval_days: int = 0
    repetitions: int = 0
    lapses: int = 0
    last_review: date | None = None
    due_date: date | None = None

    def is_due(self, on: date) -> bool:
        return self.due_date is not None and on >= self.due_date

    def days_overdue(self, on: date) -> int:
        if self.due_date is None:
            return 0
        return max(0, (on - self.due_date).days)


def updated_ease(ease: float, quality: int) -> float:
    """Classic SM-2 ease-factor update, clamped to [1.3, 2.8]."""
    if not 0 <= quality <= 5:
        raise ValueError(f"quality must be 0..5, got {quality}")
    new = ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    return round(min(MAX_EASE, max(MIN_EASE, new)), 4)


def review(state: ReviewState, quality: int, on: date) -> ReviewState:
    """Apply one graded review and return the next state.

    Failed recall (quality < 3) resets repetitions and schedules a re-learn
    tomorrow. Successful recall follows the SM-2 ladder: 1 day, 6 days, then
    previous interval x ease factor.
    """
    ease = updated_ease(state.ease, quality)
    if quality < PASS_QUALITY:
        return replace(
            state,
            ease=ease,
            interval_days=1,
            repetitions=0,
            lapses=state.lapses + 1,
            last_review=on,
            due_date=on + timedelta(days=1),
        )
    reps = state.repetitions + 1
    if reps == 1:
        interval = 1
    elif reps == 2:
        interval = 6
    else:
        interval = max(1, round(state.interval_days * ease))
    return replace(
        state,
        ease=ease,
        interval_days=interval,
        repetitions=reps,
        last_review=on,
        due_date=on + timedelta(days=interval),
    )


def retention_estimate(state: ReviewState, on: date) -> float:
    """Estimated recall probability (0..1) on a given date.

    Exponential forgetting curve anchored on the SM-2 interval: retention is
    ~0.9 at the due date and decays afterwards. A topic never reviewed has
    retention 0; one reviewed today is ~1.
    """
    if state.last_review is None or state.interval_days <= 0:
        return 0.0
    elapsed = (on - state.last_review).days
    if elapsed <= 0:
        return 1.0
    # decay constant chosen so retention(interval) = 0.9
    k = -math.log(0.9) / state.interval_days
    return round(math.exp(-k * elapsed), 4)


def due_topics(states: list[ReviewState], on: date) -> list[ReviewState]:
    """States due for review on/before `on`, most overdue first."""
    due = [s for s in states if s.is_due(on)]
    return sorted(due, key=lambda s: (-s.days_overdue(on), s.topic_id))


def state_to_dict(state: ReviewState, on: date | None = None) -> dict:
    out = {
        "topic_id": state.topic_id,
        "ease": state.ease,
        "interval_days": state.interval_days,
        "repetitions": state.repetitions,
        "lapses": state.lapses,
        "last_review": state.last_review.isoformat() if state.last_review else None,
        "due_date": state.due_date.isoformat() if state.due_date else None,
    }
    if on is not None:
        out["is_due"] = state.is_due(on)
        out["days_overdue"] = state.days_overdue(on)
        out["retention_estimate"] = retention_estimate(state, on)
    return out
