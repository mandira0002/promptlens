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


def test_json_valid_plain_and_fenced():
    assert json_valid('{"a": 1}', "") == 1.0
    assert json_valid('```json\n{"name": "Maria Lopez", "age": 34}\n```', '{"name": "maria lopez", "age": 34}') == 1.0


def test_json_valid_partial_and_invalid():
    assert json_valid('{"name": "Maria", "age": 34}', '{"name": "Maria Lopez", "age": 34}') == 0.5
    assert json_valid("not json", '{"a": 1}') == 0.0


def test_llm_judge_stub_and_unknown_method():
    assert llm_judge("x", "y") is None
    with pytest.raises(ValueError):
        score("nope", "x", "y")
