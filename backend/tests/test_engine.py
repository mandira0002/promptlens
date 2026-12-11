from app.connectors import Completion, Connector, ConnectorUnavailable
from app.engine import execute_run, summarize
from app.models import ModelConfig, Run, TestCase, TestSuite


class FakeConnector(Connector):
    provider = "fake"

    def __init__(self, answers):
        self.answers = answers

    def generate(self, model, prompt):
        return Completion(text=self.answers[prompt], latency_ms=100.0, prompt_tokens=10,
                          completion_tokens=5, metrics={"tokens_per_s": 5.0})


class DownConnector(Connector):
    provider = "down"

    def generate(self, model, prompt):
        raise ConnectorUnavailable("no key")


def _setup(db):
    suite = TestSuite(name="s", cases=[
        TestCase(prompt="p1", expected="yes", scoring_method="exact_match"),
        TestCase(prompt="p2", expected='{"a": 1}', scoring_method="json_valid"),
    ])
    good = ModelConfig(provider="fake", name="m", input_cost_per_mtok=1.0, output_cost_per_mtok=2.0)
    bad = ModelConfig(provider="down", name="cloud")
    db.add_all([suite, good, bad])
    db.commit()
    run = Run(suite_id=suite.id)
    db.add(run)
    db.commit()
    return run, good, bad


def test_execute_run_scores_costs_and_errors(db):
    run, good, bad = _setup(db)
    fake = FakeConnector({"p1": "Yes", "p2": "not json"})
    execute_run(db, run, [good, bad], lambda p: fake if p == "fake" else DownConnector())

    assert run.status == "done" and run.finished_at is not None
    assert len(run.results) == 4
    good_results = [r for r in run.results if r.model_config_id == good.id]
    assert [r.score for r in good_results] == [1.0, 0.0]
    assert good_results[0].cost_usd == round(10 * 1 / 1e6 + 5 * 2 / 1e6, 8)
    assert all(r.error == "no key" for r in run.results if r.model_config_id == bad.id)

    summary = {s["model"]: s for s in summarize(run)}
    assert summary["fake:m"]["avg_score"] == 0.5
    assert summary["fake:m"]["avg_tokens_per_s"] == 5.0
    assert summary["down:cloud"]["errors"] == 2 and summary["down:cloud"]["avg_score"] is None


def test_rescore_uses_updated_expected(db):
    from app.engine import rescore_run

    run, good, bad = _setup(db)
    fake = FakeConnector({"p1": "Yes", "p2": '{"a": 1}'})
    execute_run(db, run, [good], lambda p: fake)
    assert [r.score for r in run.results] == [1.0, 1.0]
    case = db.get(TestCase, run.results[0].test_case_id)
    case.expected = "no"
    db.commit()
    rescore_run(db, run)
    assert [r.score for r in run.results] == [0.0, 1.0]
