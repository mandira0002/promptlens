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


def test_seed_updates_changed_expected(session_factory, tmp_path, monkeypatch):
    import json as _json

    f = tmp_path / "s.json"
    f.write_text(_json.dumps({"name": "x", "description": "", "cases": [
        {"prompt": "p", "expected": "a", "scoring_method": "exact_match"}]}))
    monkeypatch.setattr(seed_module, "SEEDS", tmp_path)
    seed_module.seed()
    f.write_text(_json.dumps({"name": "x", "description": "", "cases": [
        {"prompt": "p", "expected": "b", "scoring_method": "exact_match"}]}))
    seed_module.seed()
    with session_factory() as db:
        from app.models import TestCase

        assert [c.expected for c in db.query(TestCase).all()] == ["b"]
