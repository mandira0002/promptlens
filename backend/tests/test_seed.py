import json
from pathlib import Path

import seed as seed_module
from app.scoring import SCORERS


def test_seed_files_are_valid_and_sized():
    files = sorted(Path(seed_module.SEEDS).glob("*.json"))
    assert len(files) >= 3
    for f in files:
        data = json.loads(f.read_text())
        assert len(data["cases"]) >= 20, f.name
        assert len({c["prompt"] for c in data["cases"]}) == len(data["cases"]), f"duplicate prompt in {f.name}"
        for c in data["cases"]:
            assert c["scoring_method"] in SCORERS
            if c["scoring_method"] == "json_valid":
                json.loads(c["expected"])


def test_seed_is_idempotent(session_factory):
    first = seed_module.seed()
    second = seed_module.seed()
    assert first == second
    with session_factory() as db:
        from app.models import TestCase

        assert db.query(TestCase).count() == 60
