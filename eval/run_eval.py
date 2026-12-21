"""Offline evaluation: Parhlo prioritised allocation vs naive equal-split.

SYNTHETIC SIMULATION — no real student data. We simulate seeded synthetic
students (random per-topic mastery, harder topics weaker) with a constrained
study budget before an MDCAT exam (45 days x 180 min/day — the realistic
"exam is close, time is short" case where prioritisation actually matters;
with unlimited time every strategy converges). Each strategy distributes the same total minutes
across topics; mastery then improves with diminishing returns
(gain = gap x (1 - exp(-minutes / tau)), tau proportional to topic learning
time). We compare the resulting weightage-based predicted score and how much
of the weak-topic marks-at-stake each strategy covers.

Run: python eval/run_eval.py   (writes eval/results.json)
"""
from __future__ import annotations

import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from parhlo.diagnostics import predicted_score  # noqa: E402
from parhlo.planner import build_plan, PlanRequest  # noqa: E402
from parhlo.syllabus import get_curriculum  # noqa: E402

SEED = 20261217
N_STUDENTS = 300
DAYS_TO_EXAM = 45
MINUTES_PER_DAY = 180


def learn(mastery: float, minutes: float, est_hours: float) -> float:
    tau = est_hours * 60 * 0.6  # minutes to close ~63% of the remaining gap
    return mastery + (1 - mastery) * (1 - math.exp(-minutes / tau)) if minutes else mastery


def simulate() -> dict:
    curriculum = get_curriculum("mdcat")
    topics = curriculum.topics
    rng = random.Random(SEED)
    start = date(2027, 1, 1)
    exam = start + timedelta(days=DAYS_TO_EXAM)
    budget = DAYS_TO_EXAM * MINUTES_PER_DAY

    rows = {"parhlo": [], "equal_split": []}
    weak_coverage = {"parhlo": [], "equal_split": []}
    feasible_count = 0

    for _ in range(N_STUDENTS):
        mastery = {
            t.id: min(0.95, max(0.03, rng.betavariate(2.2, 2.6) - 0.05 * (t.difficulty - 3)))
            for t in topics
        }
        weak = [t for t in topics if mastery[t.id] < 0.6]
        weak_stake = sum(t.weightage * (1 - mastery[t.id]) for t in weak)

        # Parhlo: real planner allocation (learn + revision minutes scheduled).
        plan = build_plan(PlanRequest(topics=topics, mastery=mastery,
                                      start_date=start, exam_date=exam,
                                      minutes_per_day=MINUTES_PER_DAY))
        feasible_count += int(plan["feasibility"]["feasible"])
        parhlo_minutes: dict[str, float] = {t.id: 0.0 for t in topics}
        for day in plan["days"]:
            for s in day["sessions"]:
                # Revision minutes consolidate at half the learning rate.
                parhlo_minutes[s["topic_id"]] += s["minutes"] * (1.0 if s["kind"] == "learn" else 0.5)

        # Baseline: same total budget split equally across every topic.
        equal_minutes = {t.id: budget / len(topics) for t in topics}

        for name, minutes in (("parhlo", parhlo_minutes), ("equal_split", equal_minutes)):
            after = {t.id: learn(mastery[t.id], minutes[t.id], t.est_hours) for t in topics}
            rows[name].append(predicted_score(topics, after, curriculum.total_marks))
            covered = sum(t.weightage * (after[t.id] - mastery[t.id]) for t in weak)
            weak_coverage[name].append(covered / weak_stake if weak_stake else 1.0)

    def mean(xs: list[float]) -> float:
        return round(sum(xs) / len(xs), 2)

    results = {
        "simulation": "synthetic students, seeded; no real student data",
        "seed": SEED,
        "students": N_STUDENTS,
        "curriculum": "mdcat",
        "days_to_exam": DAYS_TO_EXAM,
        "minutes_per_day": MINUTES_PER_DAY,
        "parhlo_mean_predicted_score": mean(rows["parhlo"]),
        "equal_split_mean_predicted_score": mean(rows["equal_split"]),
        "score_gain_vs_equal_split": round(mean(rows["parhlo"]) - mean(rows["equal_split"]), 2),
        "parhlo_weak_topic_coverage_pct": round(100 * mean(weak_coverage["parhlo"]), 1),
        "equal_split_weak_topic_coverage_pct": round(100 * mean(weak_coverage["equal_split"]), 1),
        "feasible_plans_pct": round(100 * feasible_count / N_STUDENTS, 1),
        "total_marks": curriculum.total_marks,
    }
    return results


def main() -> int:
    results = simulate()
    out = Path(__file__).with_name("results.json")
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print("Parhlo offline evaluation (SYNTHETIC simulation, seeded — no real student data)")
    print(f"  students simulated        : {results['students']} "
          f"({results['days_to_exam']} days x {results['minutes_per_day']} min/day, MDCAT)")
    print(f"  Parhlo predicted score    : {results['parhlo_mean_predicted_score']} / {results['total_marks']:.0f}")
    print(f"  Equal-split predicted     : {results['equal_split_mean_predicted_score']} / {results['total_marks']:.0f}")
    print(f"  Gain vs equal split       : +{results['score_gain_vs_equal_split']} marks")
    print(f"  Weak-topic coverage       : Parhlo {results['parhlo_weak_topic_coverage_pct']}% "
          f"vs equal-split {results['equal_split_weak_topic_coverage_pct']}%")
    print(f"  Feasible plans            : {results['feasible_plans_pct']}%")
    print(f"  Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
