from datetime import date, timedelta

import pytest

from parhlo.syllabus import Topic, get_curriculum


@pytest.fixture
def mdcat():
    return get_curriculum("mdcat")


@pytest.fixture
def small_topics() -> tuple[Topic, ...]:
    return (
        Topic("a", "Alpha", "Physics", 50.0, 3, 10),
        Topic("b", "Beta", "Chemistry", 30.0, 5, 20),
        Topic("c", "Gamma", "Biology", 20.0, 1, 5),
    )


@pytest.fixture
def start() -> date:
    return date(2027, 1, 4)  # Monday


@pytest.fixture
def exam(start) -> date:
    return start + timedelta(days=60)
