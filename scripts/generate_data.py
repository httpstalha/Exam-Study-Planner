"""Regenerate data/sample_topics.csv from the built-in MDCAT curriculum."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from parhlo.syllabus import get_curriculum  # noqa: E402


def main() -> int:
    out = Path(__file__).resolve().parents[1] / "data" / "sample_topics.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    topics = get_curriculum("mdcat").topics
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "name", "subject", "weightage", "difficulty", "est_hours"])
        for t in topics:
            writer.writerow([t.id, t.name, t.subject, t.weightage, t.difficulty, t.est_hours])
    print(f"wrote {len(topics)} topics to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
