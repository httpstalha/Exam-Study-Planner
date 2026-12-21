# 📚 Parhlo — Study Planner

[![CI](https://github.com/httpstalha/Exam-Study-Planner/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/Exam-Study-Planner/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Exam date fixed hai, time kam hai — pehle kya parhna chahiye?**
Parhlo plans backwards from your exam date for Pakistani board, FSc and MDCAT
students: it ranks every syllabus topic by the marks actually at stake
(weightage × mastery gap), schedules day-by-day study blocks, reserves the
final stretch for revision, and tells you honestly whether your plan fits —
and if not, exactly how many extra minutes per day you need.

## The problem

Most students study by habit: favourite subjects first, easy chapters first,
everything equally. But exams don't reward effort equally — in MDCAT, Biology
alone is 68 of 200 MCQs while Logical Reasoning is 6. An hour spent on a
high-weightage weak topic can be worth several times an hour spent polishing
a topic you already know. Students also discover too late that the syllabus
doesn't fit in the remaining days, and revise too early (then forget) or not
at all. Parhlo turns weightage, mastery, forgetting curves and the calendar
into one concrete daily plan.

## What it does

- **Built-in curricula** — MDCAT (subject split matches the real paper:
  Biology 34%, Chemistry 27%, Physics 27%, English 9%, Logical Reasoning 3%),
  Matric Science and FSc Pre-Medical, each topic with weightage, difficulty
  and estimated learning hours. Custom topic lists load from CSV or the API.
- **Backward planning** — from exam date to today, with a configurable
  revision reserve (default last 15% of study days) and optional weekly rest
  days.
- **Weightage × mastery-gap prioritisation** — priority = marks at stake per
  hour, adjusted for difficulty, so limited hours buy the most marks first.
- **Feasibility check** — required vs available minutes, coverage %, and the
  extra minutes/day needed when the plan doesn't fit. No false comfort.
- **SM-2 spaced repetition** — grade recall 0–5 after a session; ease factor,
  interval ladder (1d → 6d → ×ease), lapse handling, due/overdue lists and a
  retention estimate per topic.
- **Mock-test diagnostics** — attempted/correct per topic updates mastery
  (Bayesian-style smoothing), flags weak topics ranked by marks at stake,
  breaks mastery down by subject, and predicts your score out of total marks.
- **Three interfaces** — FastAPI service, Streamlit dashboard and a CLI, all
  sharing one tested core.

## Quick start

```bash
pip install -r requirements.txt

# CLI — MDCAT plan to an exam date, with seeded synthetic demo mastery
PYTHONPATH=src python -m parhlo.cli plan --curriculum mdcat \
    --exam-date 2027-08-15 --minutes-per-day 240 --demo-mastery

# CLI — your own topic list (id,name,subject,weightage,difficulty,est_hours)
PYTHONPATH=src python -m parhlo.cli plan --topics-csv data/sample_topics.csv \
    --exam-date 2027-06-04 --rest-weekdays 4 --json

# CLI — SM-2 review grading and mock diagnostics
PYTHONPATH=src python -m parhlo.cli review --topic bio_genetics --quality 4
PYTHONPATH=src python -m parhlo.cli diagnose --curriculum mdcat
PYTHONPATH=src python -m parhlo.cli curricula

# API
PYTHONPATH=src uvicorn parhlo.api:app --reload   # http://127.0.0.1:8000/docs

# Dashboard
PYTHONPATH=src streamlit run app.py
```

Or with Docker:

```bash
docker compose up --build   # API on :8000, dashboard on :8501
```

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Service status and version |
| `GET /curricula` | Built-in curricula with subject weightages |
| `POST /plan` | Day-by-day plan + feasibility for a curriculum or custom topics |
| `POST /review` | Apply an SM-2 graded review, get the next due date |
| `POST /diagnose` | Mock results → updated mastery, weak topics, predicted score |

Example request:

```json
{
  "curriculum": "mdcat",
  "exam_date": "2027-08-15",
  "minutes_per_day": 240,
  "revision_reserve_fraction": 0.15,
  "rest_weekdays": [4],
  "mastery": {"bio_genetics": 0.3, "chem_organic": 0.55}
}
```

## How it works

1. **Required minutes** per topic scale with the gap to exam-ready mastery
   (95%) of its estimated learning hours, plus a 15% revision allowance —
   mastered topics still get light revision, never zero.
2. **Priority score** = `weightage × mastery_gap × difficulty_factor / √est_hours`
   (marks at stake per hour). Learning days are filled greedily in 25–120
   minute blocks, highest priority first.
3. **Revision reserve**: the last 15% of active days are revision-only
   (unfinished learning spills in first), filled with short revision blocks
   ordered by weightage.
4. **SM-2** schedules topic reviews on the classic ease/interval ladder;
   retention is estimated with an exponential forgetting curve anchored at
   ~90% on the due date.
5. **Diagnostics** smooth prior mastery with mock accuracy
   (`(prior×20 + correct) / (20 + attempted)`), so one small mock nudges
   rather than overwrites, and predicted score is the weightage-weighted
   mastery × total marks.

## Evaluation (synthetic simulation)

`eval/run_eval.py` is a **seeded synthetic simulation — no real student
data**. 300 synthetic MDCAT students (random per-topic mastery, harder topics
weaker) get a constrained budget of 45 days × 180 min/day. Parhlo's
prioritised allocation is compared against a naive equal-split of the same
minutes, with diminishing-returns learning per topic:

| Metric | Parhlo | Equal-split |
|---|---|---|
| Mean predicted score (of 200) | **161.36** | 156.05 |
| Weak-topic marks-at-stake covered | **71.0%** | 61.0% |

That's **+5.31 predicted marks** from prioritisation alone under time
pressure; only 17% of those cram plans were fully feasible, which is exactly
when ranking matters. With unlimited time every strategy converges — the
simulation deliberately tests the constrained case. Reproduce with
`python eval/run_eval.py` (writes `eval/results.json`).

## Tests

```bash
python -m pytest -q   # 96 tests: SM-2 memory, planner, diagnostics,
                      # syllabus/data, API (TestClient) and CLI
```

## Limitations

- Topic weightages and learning-hour estimates are planning approximations
  based on published subject distributions, not official board chapter-wise
  data; adjust via custom topics for your board/academy.
- Mastery is self-reported or mock-derived; garbage in, garbage out.
- The learning/forgetting models (SM-2, exponential retention) are
  well-established heuristics, not fitted to any individual student.
- No accounts or persistence yet — state (mastery, review states) is passed
  in per request, which keeps the API stateless but means clients store it.

## Roadmap

- Per-student persistence (SQLite) with review history and streaks
- Chapter-level weightages per BISE board; Urdu-medium topic names
- Mock-test import from CSV/Excel academy result sheets
- Daily reminder export (calendar .ics) and WhatsApp-friendly plan summary
- Adaptive re-planning: missed days automatically re-rank remaining topics

## License

MIT © 2026 Muhammad Talha Mazhar
