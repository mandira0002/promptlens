"""Scorers return a float in [0, 1], or None when the method can't score yet."""
import json
import re


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().strip(".").strip()).lower()


def exact_match(response: str, expected: str) -> float:
    return 1.0 if _norm(response) == _norm(expected) else 0.0


def contains_keywords(response: str, expected: str) -> float:
    """`expected` is a comma-separated keyword list; score = fraction found (case-insensitive)."""
    keywords = [k.strip().lower() for k in expected.split(",") if k.strip()]
    if not keywords:
        return 0.0
    text = response.lower()
    return sum(k in text for k in keywords) / len(keywords)


def _extract_json(text: str):
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


def json_valid(response: str, expected: str) -> float:
    """1.0 if the response parses as JSON. If `expected` is a JSON object, also require
    each of its keys to be present with an equal value (strings compared case-insensitively);
    partial credit for partial matches."""
    try:
        got = _extract_json(response)
    except (json.JSONDecodeError, ValueError):
        return 0.0
    if not expected.strip():
        return 1.0
    want = json.loads(expected)
    if not isinstance(want, dict) or not isinstance(got, dict):
        return 1.0 if got == want else 0.0

    def eq(a, b):
        if isinstance(a, str) and isinstance(b, str):
            return _norm(a) == _norm(b)
        return a == b

    return sum(k in got and eq(got[k], v) for k, v in want.items()) / len(want) if want else 1.0


def llm_judge(response: str, expected: str) -> float | None:
    # TODO: call a judge model with a rubric. Not implemented in the MVP.
    return None


SCORERS = {
    "exact_match": exact_match,
    "contains_keywords": contains_keywords,
    "json_valid": json_valid,
    "llm_judge": llm_judge,
}


def score(method: str, response: str, expected: str) -> float | None:
    try:
        fn = SCORERS[method]
    except KeyError:
        raise ValueError(f"Unknown scoring method: {method}") from None
    return fn(response, expected)
