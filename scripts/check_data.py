"""Sanity-check built-in curricula and the sample CSV (weightages sum to ~100)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from parhlo.data import load_topics_csv  # noqa: E402
from parhlo.syllabus import CURRICULA  # noqa: E402


def main() -> int:
    ok = True
    for key, curriculum in CURRICULA.items():
        total = sum(t.weightage for t in curriculum.topics)
        status = "OK" if abs(total - 100.0) < 0.51 else "FAIL"
        ok &= status == "OK"
        print(f"{key}: {len(curriculum.topics)} topics, weightage sum {total:.1f}% [{status}]")
    sample = Path(__file__).resolve().parents[1] / "data" / "sample_topics.csv"
    topics = load_topics_csv(sample)
    print(f"sample_topics.csv: {len(topics)} topics loaded [OK]")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
