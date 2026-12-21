"""CSV loading for custom topic lists and seeded synthetic demo data."""
from __future__ import annotations

import csv
import random
from pathlib import Path

from .diagnostics import MockResult
from .syllabus import Topic

REQUIRED_COLUMNS = {"id", "name", "subject", "weightage", "difficulty", "est_hours"}


def load_topics_csv(path: Path) -> list[Topic]:
    """Load custom topics: id,name,subject,weightage,difficulty,est_hours."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV missing columns: {sorted(missing)}")
        topics = [
            Topic(
                id=row["id"].strip(),
                name=row["name"].strip(),
                subject=row["subject"].strip(),
                weightage=float(row["weightage"]),
                difficulty=int(row["difficulty"]),
                est_hours=float(row["est_hours"]),
            )
            for row in reader
            if row.get("id", "").strip()
        ]
    if not topics:
        raise ValueError("CSV contained no topics")
    ids = [t.id for t in topics]
    if len(ids) != len(set(ids)):
        raise ValueError("CSV contains duplicate topic ids")
    return topics


def synthetic_mastery(topics: list[Topic] | tuple[Topic, ...],
                      seed: int = 42) -> dict[str, float]:
    """Seeded demo mastery: harder topics start weaker, like real students."""
    rng = random.Random(seed)
    return {
        t.id: round(min(0.95, max(0.05, rng.betavariate(2.2, 2.6) - 0.05 * (t.difficulty - 3))), 3)
        for t in topics
    }


def synthetic_mock(topics: list[Topic] | tuple[Topic, ...],
                   mastery: dict[str, float], seed: int = 42,
                   questions_per_topic: int = 20) -> list[MockResult]:
    """Seeded mock results consistent with a mastery map."""
    rng = random.Random(seed)
    results = []
    for t in topics:
        p = min(0.98, max(0.02, mastery.get(t.id, 0.0)))
        correct = sum(1 for _ in range(questions_per_topic) if rng.random() < p)
        results.append(MockResult(t.id, questions_per_topic, correct))
    return results
