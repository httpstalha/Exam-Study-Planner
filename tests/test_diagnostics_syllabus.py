import pytest

from parhlo.data import load_topics_csv, synthetic_mastery, synthetic_mock
from parhlo.diagnostics import MockResult, diagnose, predicted_score, update_mastery
from parhlo.syllabus import CURRICULA, Topic, get_curriculum, list_curricula


# --- syllabus ---------------------------------------------------------------

@pytest.mark.parametrize("key", ["mdcat", "matric_science", "fsc_pre_medical"])
def test_curriculum_weightages_sum_to_100(key):
    total = sum(t.weightage for t in get_curriculum(key).topics)
    assert total == pytest.approx(100.0, abs=0.51)


def test_mdcat_subject_distribution_matches_exam():
    weights = get_curriculum("mdcat").subject_weightage()
    assert weights["Biology"] == pytest.approx(34.0)   # 68/200 MCQs
    assert weights["Chemistry"] == pytest.approx(27.0)  # 54/200
    assert weights["Physics"] == pytest.approx(27.0)
    assert weights["English"] == pytest.approx(9.0)
    assert weights["Logical Reasoning"] == pytest.approx(3.0)


def test_unknown_curriculum_rejected():
    with pytest.raises(ValueError):
        get_curriculum("css")


def test_topic_lookup_and_missing():
    mdcat = get_curriculum("mdcat")
    assert mdcat.topic("bio_genetics").subject == "Biology"
    with pytest.raises(ValueError):
        mdcat.topic("nope")


@pytest.mark.parametrize("kwargs", [
    {"weightage": 0}, {"weightage": 101}, {"difficulty": 0},
    {"difficulty": 6}, {"est_hours": 0},
])
def test_invalid_topic_rejected(kwargs):
    base = dict(id="t", name="T", subject="S", weightage=10.0, difficulty=3, est_hours=5)
    with pytest.raises(ValueError):
        Topic(**{**base, **kwargs})


def test_list_curricula_shape():
    listed = list_curricula()
    assert {c["key"] for c in listed} == set(CURRICULA)
    assert all(c["topic_count"] > 0 and c["subjects"] for c in listed)


# --- diagnostics ------------------------------------------------------------

def test_mock_result_validation():
    with pytest.raises(ValueError):
        MockResult("a", attempted=10, correct=11)
    with pytest.raises(ValueError):
        MockResult("a", attempted=-1, correct=0)


def test_update_mastery_perfect_mock_raises():
    assert update_mastery(0.4, MockResult("a", 20, 20)) > 0.4


def test_update_mastery_zero_mock_lowers():
    assert update_mastery(0.8, MockResult("a", 20, 0)) < 0.8


def test_update_mastery_no_attempts_keeps_prior():
    assert update_mastery(0.55, MockResult("a", 0, 0)) == 0.55


def test_bigger_mock_moves_mastery_more():
    small = update_mastery(0.5, MockResult("a", 5, 5))
    big = update_mastery(0.5, MockResult("a", 100, 100))
    assert big > small > 0.5


def test_predicted_score_full_and_zero_mastery(small_topics):
    full = {t.id: 1.0 for t in small_topics}
    assert predicted_score(small_topics, full, 200) == 200.0
    assert predicted_score(small_topics, {}, 200) == 0.0


def test_predicted_score_weighted(small_topics):
    # a=50% weight at full mastery -> half of 200
    assert predicted_score(small_topics, {"a": 1.0}, 200) == 100.0


def test_diagnose_weak_topics_sorted_by_marks_at_stake(small_topics):
    out = diagnose(small_topics, {}, [MockResult("a", 20, 2),
                                      MockResult("c", 20, 2)], total_marks=200)
    weak_ids = [w["topic_id"] for w in out["weak_topics"]]
    assert weak_ids[0] == "a"  # 50% weightage beats c's 20%
    assert out["recommendations"]


def test_diagnose_strong_topics_detected(small_topics):
    out = diagnose(small_topics, {"a": 0.95}, [MockResult("a", 20, 19)])
    assert "a" in [s["topic_id"] for s in out["strong_topics"]]


def test_diagnose_unknown_topic_rejected(small_topics):
    with pytest.raises(ValueError):
        diagnose(small_topics, {}, [MockResult("zzz", 10, 5)])


def test_diagnose_subject_mastery(small_topics):
    out = diagnose(small_topics, {"a": 1.0}, [])
    assert out["subject_mastery"]["Physics"]["mastery"] == 1.0
    assert out["subject_mastery"]["Physics"]["weightage_pct"] == 50.0


def test_diagnose_score_moves_with_mock(small_topics):
    out = diagnose(small_topics, {"a": 0.5, "b": 0.5, "c": 0.5},
                   [MockResult("a", 40, 40)], total_marks=200)
    assert out["predicted_score_after"] > out["predicted_score_before"]


# --- data -------------------------------------------------------------------

def test_sample_csv_loads(tmp_path):
    from pathlib import Path
    sample = Path(__file__).resolve().parents[1] / "data" / "sample_topics.csv"
    topics = load_topics_csv(sample)
    assert len(topics) == 17
    assert sum(t.weightage for t in topics) == pytest.approx(100.0)


def test_csv_missing_column_rejected(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("id,name\na,Alpha\n")
    with pytest.raises(ValueError):
        load_topics_csv(bad)


def test_csv_duplicate_ids_rejected(tmp_path):
    dup = tmp_path / "dup.csv"
    dup.write_text("id,name,subject,weightage,difficulty,est_hours\n"
                   "a,A,S,50,3,5\na,A2,S,50,3,5\n")
    with pytest.raises(ValueError):
        load_topics_csv(dup)


def test_synthetic_data_deterministic(mdcat):
    m1 = synthetic_mastery(mdcat.topics, seed=7)
    m2 = synthetic_mastery(mdcat.topics, seed=7)
    assert m1 == m2
    assert all(0 <= v <= 1 for v in m1.values())
    mock = synthetic_mock(mdcat.topics, m1, seed=7)
    assert len(mock) == len(mdcat.topics)
    assert all(0 <= r.correct <= r.attempted for r in mock)
