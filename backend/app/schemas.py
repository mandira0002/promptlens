from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ScoringMethod = Literal["exact_match", "contains_keywords", "json_valid", "llm_judge"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TestCaseIn(BaseModel):
    prompt: str
    expected: str = ""
    scoring_method: ScoringMethod = "exact_match"


class TestCaseOut(ORM, TestCaseIn):
    id: int
    suite_id: int


class TestSuiteIn(BaseModel):
    name: str
    description: str = ""
    cases: list[TestCaseIn] = []


class TestSuiteUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class TestSuiteOut(ORM):
    id: int
    name: str
    description: str
    created_at: datetime
    cases: list[TestCaseOut]


class ModelIn(BaseModel):
    provider: Literal["ollama", "openai"]
    name: str
    input_cost_per_mtok: float = 0.0
    output_cost_per_mtok: float = 0.0


class RunIn(BaseModel):
    suite_id: int
    models: list[ModelIn] = Field(min_length=1)


class ResultOut(ORM):
    id: int
    test_case_id: int
    model: str
    response: str
    error: str | None
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    score: float | None
    device_metrics: dict


class RunOut(ORM):
    id: int
    suite_id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    summary: list[dict] = []
    results: list[ResultOut] = []
