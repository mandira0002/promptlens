"""Load the sample suite into the database: `python seed.py` (from backend/)."""
import json
from pathlib import Path

from sqlalchemy import select

from app.database import SessionLocal, init_db
from app.models import TestCase, TestSuite


def seed(path: Path = Path(__file__).parent / "seeds" / "sample_suite.json") -> int:
    init_db()
    data = json.loads(path.read_text())
    with SessionLocal() as db:
        existing = db.scalar(select(TestSuite).where(TestSuite.name == data["name"]))
        if existing:
            print(f"Suite '{data['name']}' already exists (id={existing.id})")
            return existing.id
        suite = TestSuite(name=data["name"], description=data["description"],
                          cases=[TestCase(**c) for c in data["cases"]])
        db.add(suite)
        db.commit()
        print(f"Created suite '{suite.name}' (id={suite.id}) with {len(suite.cases)} cases")
        return suite.id


if __name__ == "__main__":
    seed()
