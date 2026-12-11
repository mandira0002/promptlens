import pytest

from app.scoring import contains_keywords, exact_match, json_valid, llm_judge, score


@pytest.mark.parametrize("resp,exp,want", [
    ("Negative", "negative", 1.0),
    ("  negative.\n", "negative", 1.0),
    ("It is negative", "negative", 0.0),
])
def test_exact_match(resp, exp, want):
    assert exact_match(resp, exp) == want


def test_contains_keywords_partial():
    assert contains_keywords("It controls the Temperature.", "temperature, heat") == 0.5
    assert contains_keywords("anything", "") == 0.0
    assert contains_keywords("It has four cores.", "quad|four") == 1.0


def test_json_valid_plain_and_fenced():
    assert json_valid('{"a": 1}', "") == 1.0
    assert json_valid('```json\n{"name": "Maria Lopez", "age": 34}\n```', '{"name": "maria lopez", "age": 34}') == 1.0


def test_json_valid_partial_and_invalid():
    assert json_valid('{"name": "Maria", "age": 34}', '{"name": "Maria Lopez", "age": 34}') == 0.5
    assert json_valid("not json", '{"a": 1}') == 0.0


def test_unknown_method():
    with pytest.raises(ValueError):
        score("nope", "x", "y")


class FakeJudge:
    def __init__(self, text=None, exc=None):
        self.text, self.exc, self.calls = text, exc, []

    def generate(self, model, prompt):
        from app.connectors import Completion

        self.calls.append((model, prompt))
        if self.exc:
            raise self.exc
        return Completion(text=self.text, latency_ms=1.0)


def test_llm_judge_parses_score_and_sends_context():
    j = FakeJudge('```json\n{"score": 0.5}\n```')
    assert llm_judge("It slows down.", "Slows to protect from heat.", prompt="Why?", connector=j, model="m") == 0.5
    model, prompt = j.calls[0]
    assert model == "m" and "Why?" in prompt and "Slows to protect from heat." in prompt and "It slows down." in prompt


def test_llm_judge_clamps_and_handles_failures():
    from app.connectors import ConnectorUnavailable

    assert llm_judge("a", "b", connector=FakeJudge('{"score": 7}')) == 1.0
    assert llm_judge("a", "b", connector=FakeJudge("not json")) is None
    assert llm_judge("a", "b", connector=FakeJudge(exc=ConnectorUnavailable("no key"))) is None
    assert llm_judge("a", "b", connector=FakeJudge(exc=TimeoutError())) is None


def test_llm_judge_without_key_is_unscored(monkeypatch):
    import dataclasses

    from app.connectors import openai_connector

    no_key = dataclasses.replace(openai_connector.settings, openai_api_key=None)
    monkeypatch.setattr(openai_connector, "settings", no_key)
    assert score("llm_judge", "a", "b", prompt="q") is None
