import time

from app.config import settings
from app.connectors.base import Completion, Connector, ConnectorUnavailable


class OpenAIConnector(Connector):
    provider = "openai"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.openai_api_key

    def generate(self, model: str, prompt: str) -> Completion:
        if not self.api_key:
            raise ConnectorUnavailable("OPENAI_API_KEY is not set; skipping OpenAI models")
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, timeout=settings.request_timeout_s)
        start = time.perf_counter()
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        latency_ms = (time.perf_counter() - start) * 1000
        usage = resp.usage
        return Completion(
            text=resp.choices[0].message.content or "",
            latency_ms=round(latency_ms, 1),
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
        )
