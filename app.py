"""Streamlit dashboard. Run: PYTHONPATH=src streamlit run app.py"""
from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from parhlo.data import synthetic_mastery, synthetic_mock
from parhlo.service import curricula, make_plan, run_diagnosis
from parhlo.syllabus import get_curriculum

st.set_page_config(page_title="Parhlo — Study Planner", page_icon="📚", layout="wide")
st.title("📚 Parhlo — Study Planner")
st.caption("Backward planning from your exam date: weightage × mastery-gap "
           "prioritisation, SM-2 spaced repetition, mock-test diagnostics.")

keys = [c["key"] for c in curricula()["curricula"]]
with st.sidebar:
    curriculum_key = st.selectbox("Curriculum", keys)
    exam_date = st.date_input("Exam date", value=date.today() + timedelta(days=90))
    minutes = st.slider("Study minutes per day", 60, 720, 240, step=30)
    demo = st.checkbox("Use synthetic demo mastery", value=True)
    seed = st.number_input("Demo seed", value=42, step=1)

curriculum = get_curriculum(curriculum_key)
mastery = synthetic_mastery(curriculum.topics, seed=int(seed)) if demo else {}

try:
    plan = make_plan(curriculum_key=curriculum_key, mastery=mastery,
                     exam_date=exam_date, minutes_per_day=minutes)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

feas = plan["feasibility"]
cols = st.columns(4)
cols[0].metric("Days to exam", plan["days_until_exam"])
cols[1].metric("Learn / revision days", f"{plan['learn_days']} / {plan['revision_days']}")
cols[2].metric("Required minutes", f"{feas['required_minutes']:,}")
cols[3].metric("Feasible?", "Yes ✅" if feas["feasible"]
               else f"No — add {feas['extra_minutes_per_day_needed']} min/day")

st.subheader("Topic priorities (marks at stake per hour)")
st.dataframe(
    [{k: p[k] for k in ("name", "subject", "weightage_pct", "mastery",
                         "priority_score", "scheduled_minutes")}
     for p in plan["topic_priorities"]],
    use_container_width=True,
)

st.subheader("Next 7 study days")
shown = 0
for day in plan["days"]:
    if not day["sessions"] or shown >= 7:
        continue
    st.markdown(f"**{day['date']}** ({day['phase']}, {day['total_minutes']} min)")
    for s in day["sessions"]:
        st.write(f"- {s['minutes']} min {s['kind']}: {s['topic_name']} ({s['subject']})")
    shown += 1

st.subheader("Mock-test diagnostics (synthetic demo)")
results = synthetic_mock(curriculum.topics, mastery, seed=int(seed))
diag = run_diagnosis(curriculum_key=curriculum_key, prior_mastery=mastery, results=results)
st.metric("Predicted score", f"{diag['predicted_score_after']} / {diag['total_marks']:.0f}",
          delta=round(diag["predicted_score_after"] - diag["predicted_score_before"], 1))
for rec in diag["recommendations"]:
    st.write(f"- {rec}")
