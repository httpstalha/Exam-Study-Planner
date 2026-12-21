from datetime import timedelta

import pytest

from parhlo.planner import PlanRequest, build_plan, priority_score, required_minutes
from parhlo.syllabus import Topic


def make_plan(small_topics, start, exam, **kw):
    return build_plan(PlanRequest(topics=small_topics, mastery=kw.pop("mastery", {}),
                                  start_date=start, exam_date=exam, **kw))


def test_priority_higher_for_higher_weightage():
    hi = Topic("hi", "Hi", "S", 20.0, 3, 10)
    lo = Topic("lo", "Lo", "S", 5.0, 3, 10)
    assert priority_score(hi, 0.0) > priority_score(lo, 0.0)


def test_priority_higher_for_bigger_mastery_gap():
    t = Topic("t", "T", "S", 10.0, 3, 10)
    assert priority_score(t, 0.1) > priority_score(t, 0.8)


def test_priority_zero_when_mastered():
    t = Topic("t", "T", "S", 10.0, 3, 10)
    assert priority_score(t, 0.95) == 0.0
    assert priority_score(t, 1.0) == 0.0


def test_required_minutes_decreases_with_mastery():
    t = Topic("t", "T", "S", 10.0, 3, 10)
    assert required_minutes(t, 0.0) > required_minutes(t, 0.5) > required_minutes(t, 0.95)


def test_required_minutes_mastered_is_revision_only():
    t = Topic("t", "T", "S", 10.0, 3, 10)
    assert required_minutes(t, 1.0) == 90  # 10h * 60 * 0.15


def test_plan_covers_every_day_until_exam(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam)
    assert len(plan["days"]) == 60
    assert plan["days"][0]["date"] == start.isoformat()
    assert plan["days"][-1]["date"] == (exam - timedelta(days=1)).isoformat()


def test_revision_reserve_at_end(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, revision_reserve_fraction=0.15)
    assert plan["revision_days"] == 9
    phases = [d["phase"] for d in plan["days"]]
    assert phases[-9:] == ["revision"] * 9
    assert "revision" not in phases[:-9]


def test_no_revision_reserve_when_fraction_zero(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, revision_reserve_fraction=0.0)
    assert plan["revision_days"] == 0


def test_daily_budget_never_exceeded(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, minutes_per_day=180)
    assert all(d["total_minutes"] <= 180 for d in plan["days"])


def test_blocks_within_min_max(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, minutes_per_day=240)
    blocks = [s["minutes"] for d in plan["days"] for s in d["sessions"]]
    assert blocks and all(1 <= b <= 120 for b in blocks)


def test_feasible_when_time_is_plenty(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, minutes_per_day=600,
                     mastery={"a": 0.9, "b": 0.9, "c": 0.9})
    assert plan["feasibility"]["feasible"] is True
    assert plan["feasibility"]["extra_minutes_per_day_needed"] == 0
    assert plan["unscheduled_minutes"] == 0


def test_infeasible_reports_extra_minutes(small_topics, start):
    plan = make_plan(small_topics, start, start + timedelta(days=7),
                     minutes_per_day=60)
    feas = plan["feasibility"]
    assert feas["feasible"] is False
    assert feas["shortfall_minutes"] > 0
    assert feas["extra_minutes_per_day_needed"] > 0
    assert feas["coverage_pct"] < 100


def test_rest_weekdays_have_no_sessions(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, rest_weekdays=(4,))  # Fridays
    rest = [d for d in plan["days"] if d["phase"] == "rest"]
    assert rest and all(d["sessions"] == [] for d in rest)
    assert plan["rest_days"] == len(rest)


def test_highest_priority_topic_scheduled_first_day(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, minutes_per_day=240)
    top = plan["topic_priorities"][0]["topic_id"]
    assert plan["days"][0]["sessions"][0]["topic_id"] == top


def test_priorities_sorted_descending(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, mastery={"b": 0.2})
    scores = [p["priority_score"] for p in plan["topic_priorities"]]
    assert scores == sorted(scores, reverse=True)


def test_scheduled_never_exceeds_required(small_topics, start, exam):
    plan = make_plan(small_topics, start, exam, minutes_per_day=300)
    for p in plan["topic_priorities"]:
        assert p["scheduled_minutes"] <= p["required_minutes"]


def test_mastered_topics_need_less_time(small_topics, start, exam):
    weak = make_plan(small_topics, start, exam)
    strong = make_plan(small_topics, start, exam,
                       mastery={"a": 0.95, "b": 0.95, "c": 0.95})
    assert (strong["feasibility"]["required_minutes"]
            < weak["feasibility"]["required_minutes"])


def test_revision_days_contain_revise_sessions(mdcat, start, exam):
    plan = build_plan(PlanRequest(topics=mdcat.topics, mastery={},
                                  start_date=start, exam_date=exam,
                                  minutes_per_day=480,
                                  revision_reserve_fraction=0.2))
    kinds = {s["kind"] for d in plan["days"] if d["phase"] == "revision"
             for s in d["sessions"]}
    assert "revise" in kinds


@pytest.mark.parametrize("kwargs", [
    {"minutes_per_day": 0},
    {"revision_reserve_fraction": 0.95},
    {"mastery": {"a": 1.5}},
    {"mastery": {"a": -0.1}},
    {"rest_weekdays": (7,)},
])
def test_invalid_request_rejected(small_topics, start, exam, kwargs):
    with pytest.raises(ValueError):
        make_plan(small_topics, start, exam, **kwargs)


def test_exam_before_start_rejected(small_topics, start):
    with pytest.raises(ValueError):
        make_plan(small_topics, start, start - timedelta(days=1))


def test_empty_topics_rejected(start, exam):
    with pytest.raises(ValueError):
        build_plan(PlanRequest(topics=(), mastery={}, start_date=start, exam_date=exam))
