"""Mock-test diagnostics: turn attempted/correct counts into mastery updates,
weak-topic detection and a weightage-based predicted score.
"""
from __future__ import annotations

from dataclasses import dataclass

from .syllabus import Topic

# Prior mastery is weighted as if it came from this many mock questions, so a
# small mock nudges mastery instead of overwriting it.
PRIOR_STRENGTH = 20
WEAK_THRESHOLD = 0.6
STRONG_THRESHOLD = 0.85


@dataclass(frozen=True)
class MockResult:
    topic_id: str
    attempted: int
    correct: int

    def __post_init__(self) -> None:
        if self.attempted < 0 or self.correct < 0:
            raise ValueError("attempted/correct must be non-negative")
        if self.correct > self.attempted:
            raise ValueError("correct cannot exceed attempted")

    @property
    def accuracy(self) -> float | None:
        return self.correct / self.attempted if self.attempted else None


def update_mastery(prior: float, result: MockResult,
                   prior_strength: int = PRIOR_STRENGTH) -> float:
    """Bayesian-style smoothing of prior mastery with mock accuracy."""
    if not 0 <= prior <= 1:
        raise ValueError(f"prior mastery must be 0..1, got {prior}")
    if result.attempted == 0:
        return round(prior, 4)
    posterior = (prior * prior_strength + result.correct) / (
        prior_strength + result.attempted
    )
    return round(min(1.0, max(0.0, posterior)), 4)


def predicted_score(topics: tuple[Topic, ...] | list[Topic],
                    mastery: dict[str, float], total_marks: float) -> float:
    """Expected marks = sum over topics of weightage% x mastery x total."""
    total_weight = sum(t.weightage for t in topics)
    if total_weight <= 0:
        raise ValueError("topics must have positive total weightage")
    earned = sum(t.weightage * float(mastery.get(t.id, 0.0)) for t in topics)
    return round(total_marks * earned / total_weight, 1)


def diagnose(topics: tuple[Topic, ...] | list[Topic],
             prior_mastery: dict[str, float],
             results: list[MockResult],
             total_marks: float = 100.0) -> dict:
    topics_by_id = {t.id: t for t in topics}
    updated = {t.id: float(prior_mastery.get(t.id, 0.0)) for t in topics}
    per_topic: list[dict] = []

    for result in results:
        if result.topic_id not in topics_by_id:
            raise ValueError(f"unknown topic {result.topic_id!r} in mock results")
        before = updated[result.topic_id]
        after = update_mastery(before, result)
        updated[result.topic_id] = after
        per_topic.append({
            "topic_id": result.topic_id,
            "attempted": result.attempted,
            "correct": result.correct,
            "accuracy": round(result.accuracy, 4) if result.accuracy is not None else None,
            "mastery_before": round(before, 4),
            "mastery_after": after,
        })

    def marks_at_stake(t: Topic) -> float:
        return round(t.weightage * (1 - updated[t.id]), 2)

    weak = sorted(
        (t for t in topics if updated[t.id] < WEAK_THRESHOLD),
        key=lambda t: (-marks_at_stake(t), t.id),
    )
    strong = sorted(
        (t for t in topics if updated[t.id] >= STRONG_THRESHOLD),
        key=lambda t: (-updated[t.id], t.id),
    )

    subject_mastery: dict[str, dict] = {}
    for t in topics:
        entry = subject_mastery.setdefault(
            t.subject, {"weightage_pct": 0.0, "_earned": 0.0})
        entry["weightage_pct"] += t.weightage
        entry["_earned"] += t.weightage * updated[t.id]
    subjects = {
        name: {
            "weightage_pct": round(e["weightage_pct"], 1),
            "mastery": round(e["_earned"] / e["weightage_pct"], 4)
            if e["weightage_pct"] else 0.0,
        }
        for name, e in subject_mastery.items()
    }

    before_score = predicted_score(topics, prior_mastery, total_marks)
    after_score = predicted_score(topics, updated, total_marks)
    return {
        "updated_mastery": {k: round(v, 4) for k, v in updated.items()},
        "per_topic": per_topic,
        "weak_topics": [
            {
                "topic_id": t.id, "name": t.name, "subject": t.subject,
                "weightage_pct": t.weightage, "mastery": round(updated[t.id], 4),
                "marks_at_stake_pct": marks_at_stake(t),
            }
            for t in weak
        ],
        "strong_topics": [
            {"topic_id": t.id, "name": t.name, "subject": t.subject,
             "mastery": round(updated[t.id], 4)}
            for t in strong
        ],
        "subject_mastery": subjects,
        "predicted_score_before": before_score,
        "predicted_score_after": after_score,
        "total_marks": total_marks,
        "recommendations": [
            f"Focus next on {t.name} ({t.subject}): {marks_at_stake(t)}% of marks "
            f"at stake at {round(updated[t.id] * 100)}% mastery."
            for t in weak[:3]
        ],
    }
