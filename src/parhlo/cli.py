"""Command-line interface: `parhlo plan --curriculum mdcat --exam-date 2027-08-15`"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from .data import load_topics_csv, synthetic_mastery, synthetic_mock
from .memory import ReviewState
from .service import apply_review, curricula, make_plan, run_diagnosis
from .syllabus import get_curriculum


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="parhlo", description="Spaced-repetition study planner")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("curricula", help="list built-in curricula")

    plan = sub.add_parser("plan", help="build a day-by-day study plan")
    plan.add_argument("--curriculum", default="mdcat",
                      choices=["mdcat", "matric_science", "fsc_pre_medical"])
    plan.add_argument("--topics-csv", default=None,
                      help="custom topics CSV (id,name,subject,weightage,difficulty,est_hours)")
    plan.add_argument("--exam-date", type=_parse_date, default=None,
                      help="YYYY-MM-DD (default: 90 days from start)")
    plan.add_argument("--start-date", type=_parse_date, default=None)
    plan.add_argument("--minutes-per-day", type=int, default=240)
    plan.add_argument("--revision-fraction", type=float, default=0.15)
    plan.add_argument("--rest-weekdays", default="",
                      help="comma-separated weekday numbers with no study, 0=Mon..6=Sun")
    plan.add_argument("--demo-mastery", action="store_true",
                      help="use seeded synthetic mastery instead of all-zero")
    plan.add_argument("--seed", type=int, default=42)
    plan.add_argument("--json", action="store_true", help="print full JSON plan")

    rev = sub.add_parser("review", help="apply an SM-2 graded review to a topic")
    rev.add_argument("--topic", required=True)
    rev.add_argument("--quality", type=int, required=True, help="recall quality 0..5")
    rev.add_argument("--ease", type=float, default=2.5)
    rev.add_argument("--interval-days", type=int, default=0)
    rev.add_argument("--repetitions", type=int, default=0)
    rev.add_argument("--on-date", type=_parse_date, default=None)

    diag = sub.add_parser("diagnose", help="mock-test diagnostics (synthetic demo mock)")
    diag.add_argument("--curriculum", default="mdcat",
                      choices=["mdcat", "matric_science", "fsc_pre_medical"])
    diag.add_argument("--seed", type=int, default=42)
    diag.add_argument("--json", action="store_true", help="print full JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "curricula":
            print(json.dumps(curricula(), indent=2))
            return 0

        if args.command == "review":
            state = ReviewState(topic_id=args.topic, ease=args.ease,
                                interval_days=args.interval_days,
                                repetitions=args.repetitions)
            print(json.dumps(apply_review(state, args.quality, args.on_date), indent=2))
            return 0

        if args.command == "diagnose":
            curriculum = get_curriculum(args.curriculum)
            mastery = synthetic_mastery(curriculum.topics, seed=args.seed)
            results = synthetic_mock(curriculum.topics, mastery, seed=args.seed)
            out = run_diagnosis(curriculum_key=args.curriculum,
                                prior_mastery=mastery, results=results)
            if args.json:
                print(json.dumps(out, indent=2))
            else:
                print(f"{curriculum.title} — synthetic demo mock (seed {args.seed})")
                print(f"Predicted score: {out['predicted_score_before']} -> "
                      f"{out['predicted_score_after']} / {out['total_marks']:.0f}")
                print("Weak topics (most marks at stake first):")
                for w in out["weak_topics"][:5]:
                    print(f"  - {w['name']} ({w['subject']}): mastery "
                          f"{w['mastery']:.0%}, {w['marks_at_stake_pct']}% of marks at stake")
            return 0

        # plan
        start = args.start_date or date.today()
        exam = args.exam_date or (start + timedelta(days=90))
        custom = load_topics_csv(Path(args.topics_csv)) if args.topics_csv else None
        topics = custom or list(get_curriculum(args.curriculum).topics)
        mastery = synthetic_mastery(topics, seed=args.seed) if args.demo_mastery else {}
        rest = tuple(int(x) for x in args.rest_weekdays.split(",") if x.strip())
        plan = make_plan(curriculum_key=args.curriculum, custom_topics=custom,
                         mastery=mastery, start_date=start, exam_date=exam,
                         minutes_per_day=args.minutes_per_day,
                         revision_reserve_fraction=args.revision_fraction,
                         rest_weekdays=rest)
        if args.json:
            print(json.dumps(plan, indent=2))
            return 0
        feas = plan["feasibility"]
        print(f"Plan: {plan['start_date']} -> exam {plan['exam_date']} "
              f"({plan['days_until_exam']} days, {plan['learn_days']} learn + "
              f"{plan['revision_days']} revision + {plan['rest_days']} rest)")
        print(f"Required {feas['required_minutes']} min vs available "
              f"{feas['available_minutes']} min at {plan['minutes_per_day']} min/day — "
              + ("feasible ✅" if feas["feasible"] else
                 f"NOT feasible ❌ add {feas['extra_minutes_per_day_needed']} min/day"))
        print("Top priorities:")
        for p in plan["topic_priorities"][:5]:
            print(f"  - {p['name']} ({p['subject']}): weightage {p['weightage_pct']}%, "
                  f"mastery {p['mastery']:.0%}, {p['scheduled_minutes']} min scheduled")
        first = next((d for d in plan["days"] if d["sessions"]), None)
        if first:
            print(f"First study day {first['date']}:")
            for s in first["sessions"]:
                print(f"  - {s['minutes']} min {s['kind']}: {s['topic_name']}")
        return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
