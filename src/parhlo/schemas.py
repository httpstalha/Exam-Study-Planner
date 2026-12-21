"""Pydantic request schemas for the FastAPI layer."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class TopicIn(BaseModel):
    id: str
    name: str
    subject: str
    weightage: float = Field(gt=0, le=100)
    difficulty: int = Field(ge=1, le=5)
    est_hours: float = Field(gt=0)


class PlanRequestIn(BaseModel):
    curriculum: str | None = Field(
        default="mdcat",
        description="Built-in curriculum key; ignored if custom_topics given.",
    )
    custom_topics: list[TopicIn] | None = None
    mastery: dict[str, float] = Field(default_factory=dict)
    start_date: date | None = None  # defaults to today
    exam_date: date
    minutes_per_day: int = Field(default=240, gt=0, le=960)
    revision_reserve_fraction: float = Field(default=0.15, ge=0, lt=0.9)
    rest_weekdays: list[int] = Field(default_factory=list)


class ReviewStateIn(BaseModel):
    topic_id: str
    ease: float = Field(default=2.5, ge=1.3, le=2.8)
    interval_days: int = Field(default=0, ge=0)
    repetitions: int = Field(default=0, ge=0)
    lapses: int = Field(default=0, ge=0)
    last_review: date | None = None
    due_date: date | None = None


class ReviewRequestIn(BaseModel):
    state: ReviewStateIn
    quality: int = Field(ge=0, le=5)
    on_date: date | None = None  # defaults to today


class MockResultIn(BaseModel):
    topic_id: str
    attempted: int = Field(ge=0)
    correct: int = Field(ge=0)


class DiagnoseRequestIn(BaseModel):
    curriculum: str | None = "mdcat"
    custom_topics: list[TopicIn] | None = None
    total_marks: float | None = None  # defaults to curriculum total / 100
    prior_mastery: dict[str, float] = Field(default_factory=dict)
    results: list[MockResultIn]
