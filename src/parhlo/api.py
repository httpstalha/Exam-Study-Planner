"""FastAPI application. Run: uvicorn parhlo.api:app --reload"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException

from . import __version__
from .diagnostics import MockResult
from .memory import ReviewState
from .schemas import DiagnoseRequestIn, PlanRequestIn, ReviewRequestIn
from .service import apply_review, curricula, make_plan, run_diagnosis
from .syllabus import Topic

app = FastAPI(
    title="Parhlo Study Planner",
    version=__version__,
    description="Spaced-repetition study planner for Pakistani board/MDCAT/FSc "
                "students: backward planning from the exam date, weightage x "
                "mastery-gap prioritisation, SM-2 revision scheduling and "
                "mock-test diagnostics.",
)


def _topics(custom) -> list[Topic] | None:
    if not custom:
        return None
    return [Topic(**t.model_dump()) for t in custom]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/curricula")
def get_curricula() -> dict:
    return curricula()


@app.post("/plan")
def plan(req: PlanRequestIn) -> dict:
    try:
        return make_plan(
            curriculum_key=req.curriculum,
            custom_topics=_topics(req.custom_topics),
            mastery=req.mastery,
            start_date=req.start_date,
            exam_date=req.exam_date,
            minutes_per_day=req.minutes_per_day,
            revision_reserve_fraction=req.revision_reserve_fraction,
            rest_weekdays=tuple(req.rest_weekdays),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/review")
def review(req: ReviewRequestIn) -> dict:
    try:
        state = ReviewState(**req.state.model_dump())
        return apply_review(state, req.quality, req.on_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/diagnose")
def diagnose(req: DiagnoseRequestIn) -> dict:
    try:
        results = [MockResult(**r.model_dump()) for r in req.results]
        return run_diagnosis(
            curriculum_key=req.curriculum,
            custom_topics=_topics(req.custom_topics),
            total_marks=req.total_marks,
            prior_mastery=req.prior_mastery,
            results=results,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
