from datetime import date, timedelta

import pytest

from parhlo.memory import (
    MAX_EASE, MIN_EASE, ReviewState, due_topics, retention_estimate, review,
    state_to_dict, updated_ease,
)

D = date(2027, 1, 4)


def test_first_successful_review_interval_one_day():
    s = review(ReviewState("bio"), quality=4, on=D)
    assert s.interval_days == 1 and s.repetitions == 1
    assert s.due_date == D + timedelta(days=1)


def test_second_success_interval_six_days():
    s = review(review(ReviewState("bio"), 4, D), 4, D + timedelta(days=1))
    assert s.interval_days == 6 and s.repetitions == 2


def test_third_success_multiplies_by_ease():
    s = ReviewState("bio", ease=2.5, interval_days=6, repetitions=2)
    s = review(s, 4, D)
    assert s.interval_days == round(6 * s.ease) == 15


def test_failed_review_resets_and_counts_lapse():
    s = ReviewState("bio", ease=2.5, interval_days=30, repetitions=5)
    s = review(s, 1, D)
    assert s.repetitions == 0 and s.lapses == 1 and s.interval_days == 1
    assert s.due_date == D + timedelta(days=1)


@pytest.mark.parametrize("quality", [0, 1, 2])
def test_low_quality_is_failure(quality):
    assert review(ReviewState("x", repetitions=3, interval_days=10), quality, D).repetitions == 0


@pytest.mark.parametrize("quality", [3, 4, 5])
def test_pass_quality_increments_repetitions(quality):
    assert review(ReviewState("x"), quality, D).repetitions == 1


def test_perfect_recall_raises_ease():
    assert updated_ease(2.5, 5) > 2.5


def test_poor_recall_lowers_ease():
    assert updated_ease(2.5, 0) < 2.5


def test_ease_clamped_at_minimum():
    ease = 1.35
    for _ in range(10):
        ease = updated_ease(ease, 0)
    assert ease == MIN_EASE


def test_ease_clamped_at_maximum():
    ease = 2.75
    for _ in range(10):
        ease = updated_ease(ease, 5)
    assert ease == MAX_EASE


@pytest.mark.parametrize("quality", [-1, 6, 100])
def test_invalid_quality_rejected(quality):
    with pytest.raises(ValueError):
        review(ReviewState("x"), quality, D)


def test_is_due_and_overdue():
    s = ReviewState("x", due_date=D)
    assert s.is_due(D) and s.is_due(D + timedelta(days=2))
    assert not s.is_due(D - timedelta(days=1))
    assert s.days_overdue(D + timedelta(days=3)) == 3
    assert ReviewState("y").days_overdue(D) == 0


def test_retention_never_reviewed_is_zero():
    assert retention_estimate(ReviewState("x"), D) == 0.0


def test_retention_same_day_is_one():
    s = review(ReviewState("x"), 5, D)
    assert retention_estimate(s, D) == 1.0


def test_retention_at_due_date_about_ninety_percent():
    s = ReviewState("x", interval_days=10, repetitions=3, last_review=D,
                    due_date=D + timedelta(days=10))
    assert retention_estimate(s, D + timedelta(days=10)) == pytest.approx(0.9, abs=0.01)


def test_retention_decays_monotonically():
    s = ReviewState("x", interval_days=6, repetitions=2, last_review=D)
    values = [retention_estimate(s, D + timedelta(days=i)) for i in (1, 3, 6, 12, 30)]
    assert values == sorted(values, reverse=True)
    assert values[-1] < 0.7


def test_due_topics_most_overdue_first():
    states = [
        ReviewState("a", due_date=D - timedelta(days=1)),
        ReviewState("b", due_date=D - timedelta(days=5)),
        ReviewState("c", due_date=D + timedelta(days=3)),
        ReviewState("d"),
    ]
    assert [s.topic_id for s in due_topics(states, D)] == ["b", "a"]


def test_state_to_dict_round_trip_fields():
    s = review(ReviewState("bio"), 5, D)
    d = state_to_dict(s, D)
    assert d["topic_id"] == "bio" and d["due_date"] == "2027-01-05"
    assert d["retention_estimate"] == 1.0 and d["is_due"] is False


def test_long_streak_interval_grows():
    s = ReviewState("x")
    day = D
    intervals = []
    for _ in range(6):
        s = review(s, 5, day)
        intervals.append(s.interval_days)
        day = s.due_date
    assert intervals == sorted(intervals) and intervals[-1] > 60
