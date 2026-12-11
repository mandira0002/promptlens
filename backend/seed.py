"""Load every suite in seeds/*.json into the database: `python seed.py` (from backend/).

Existing suites are kept: new prompts are added, and changed expected answers or scoring methods are updated.
Re-score old runs afterwards with POST /runs/{id}/rescore.
"""
import json
from pathlib import Path

from sqlalchemy import select

from app import database
from app.models import TestCase, TestSuite

SEEDS = Path(__file__).parent / "seeds"


def seed_file(db, path: Path) -> TestSuite:
    data = json.loads(path.read_text())
    suite = db.scalar(select(TestSuite).where(TestSuite.name == data["name"]))
    if not suite:
        suite = TestSuite(name=data["name"], description=data["description"])
        db.add(suite)
    have = {c.prompt: c for c in suite.cases}
    new, updated = [], 0
    for c in data["cases"]:
        existing = have.get(c["prompt"])
        if existing is None:
            new.append(TestCase(**c))
        elif (existing.expected, existing.scoring_method) != (c["expected"], c["scoring_method"]):
            existing.expected, existing.scoring_method = c["expected"], c["scoring_method"]
            updated += 1
    suite.cases.extend(new)
    db.commit()
    print(f"Suite '{suite.name}' (id={suite.id}): {len(suite.cases)} cases, {len(new)} added, {updated} updated")
    return suite


def seed() -> list[int]:
    database.init_db()
    with database.SessionLocal() as db:
        return [seed_file(db, p).id for p in sorted(SEEDS.glob("*.json"))]


if __name__ == "__main__":
    seed()
