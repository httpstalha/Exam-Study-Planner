import json

import pytest
from fastapi.testclient import TestClient

from parhlo.api import app
from parhlo.cli import main

client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_curricula_endpoint():
    resp = client.get("/curricula")
    assert resp.status_code == 200
    keys = {c["key"] for c in resp.json()["curricula"]}
    assert keys == {"mdcat", "matric_science", "fsc_pre_medical"}


def test_plan_endpoint():
    resp = client.post("/plan", json={
        "curriculum": "mdcat", "start_date": "2027-01-04",
        "exam_date": "2027-08-15", "minutes_per_day": 240,
        "mastery": {"bio_genetics": 0.3},
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["curriculum"] == "mdcat" and body["total_marks"] == 200
    assert body["days"] and body["topic_priorities"]
    assert "feasibility" in body


def test_plan_custom_topics():
    resp = client.post("/plan", json={
        "custom_topics": [
            {"id": "x", "name": "X", "subject": "S", "weightage": 60,
             "difficulty": 3, "est_hours": 10},
            {"id": "y", "name": "Y", "subject": "S", "weightage": 40,
             "difficulty": 2, "est_hours": 5},
        ],
        "start_date": "2027-01-04", "exam_date": "2027-03-04",
    })
    assert resp.status_code == 200
    assert resp.json()["curriculum"] is None


def test_plan_invalid_exam_date_422():
    resp = client.post("/plan", json={
        "start_date": "2027-08-15", "exam_date": "2027-01-04"})
    assert resp.status_code == 422


def test_plan_unknown_curriculum_422():
    resp = client.post("/plan", json={
        "curriculum": "css", "exam_date": "2027-08-15"})
    assert resp.status_code == 422


def test_review_endpoint():
    resp = client.post("/review", json={
        "state": {"topic_id": "bio_genetics"}, "quality": 5,
        "on_date": "2027-01-04"})
    assert resp.status_code == 200
    nxt = resp.json()["next"]
    assert nxt["interval_days"] == 1 and nxt["due_date"] == "2027-01-05"


def test_review_invalid_quality_422():
    resp = client.post("/review", json={
        "state": {"topic_id": "x"}, "quality": 9})
    assert resp.status_code == 422


def test_diagnose_endpoint():
    resp = client.post("/diagnose", json={
        "curriculum": "mdcat",
        "prior_mastery": {"bio_genetics": 0.5},
        "results": [{"topic_id": "bio_genetics", "attempted": 20, "correct": 6}],
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["updated_mastery"]["bio_genetics"] < 0.5
    assert body["total_marks"] == 200


def test_diagnose_unknown_topic_422():
    resp = client.post("/diagnose", json={
        "results": [{"topic_id": "nope", "attempted": 10, "correct": 5}]})
    assert resp.status_code == 422


# --- CLI --------------------------------------------------------------------

def test_cli_curricula(capsys):
    assert main(["curricula"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["curricula"]) == 3


def test_cli_plan_summary(capsys):
    rc = main(["plan", "--curriculum", "mdcat", "--start-date", "2027-01-04",
               "--exam-date", "2027-08-15", "--demo-mastery"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Plan:" in out and "Top priorities:" in out


def test_cli_plan_json(capsys):
    rc = main(["plan", "--start-date", "2027-01-04", "--exam-date", "2027-03-04",
               "--json"])
    assert rc == 0
    plan = json.loads(capsys.readouterr().out)
    assert plan["days_until_exam"] == 59


def test_cli_plan_topics_csv(capsys):
    from pathlib import Path
    sample = Path(__file__).resolve().parents[1] / "data" / "sample_topics.csv"
    rc = main(["plan", "--topics-csv", str(sample),
               "--start-date", "2027-01-04", "--exam-date", "2027-06-04"])
    assert rc == 0
    assert "Plan:" in capsys.readouterr().out


def test_cli_review(capsys):
    rc = main(["review", "--topic", "bio_genetics", "--quality", "4",
               "--on-date", "2027-01-04"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["next"]["due_date"] == "2027-01-05"


def test_cli_diagnose(capsys):
    assert main(["diagnose", "--curriculum", "fsc_pre_medical"]) == 0
    assert "Predicted score:" in capsys.readouterr().out


def test_cli_invalid_date_returns_2(capsys):
    rc = main(["plan", "--start-date", "2027-08-15", "--exam-date", "2027-01-04"])
    assert rc == 2
    assert "error:" in capsys.readouterr().err


def test_cli_requires_subcommand():
    with pytest.raises(SystemExit):
        main([])
