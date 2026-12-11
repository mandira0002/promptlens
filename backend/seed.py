"""Load every suite in seeds/*.json into the database: `python seed.py` (from backend/).

Existing suites are kept; cases whose prompt is not in the suite yet are added.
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
    have = {c.prompt for c in suite.cases}
    new = [TestCase(**c) for c in data["cases"] if c["prompt"] not in have]
    suite.cases.extend(new)
    db.commit()
    print(f"Suite '{suite.name}' (id={suite.id}): {len(suite.cases)} cases, {len(new)} added")
    return suite


def seed() -> list[int]:
    database.init_db()
    with database.SessionLocal() as db:
        return [seed_file(db, p).id for p in sorted(SEEDS.glob("*.json"))]


if __name__ == "__main__":
    seed()
