import time

import httpx

from app.config import settings
from app.connectors.base import Completion, Connector, ConnectorUnavailable

NS = 1e9


class OllamaConnector(Connector):
    provider = "ollama"

    def __init__(self, base_url: str | None = None, timeout_s: float | None = None):
        self.base_url = (base_url or settings.ollama_url).rstrip("/")
        self.timeout_s = timeout_s or settings.request_timeout_s

    def generate(self, model: str, prompt: str) -> Completion:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "10m",
            "options": {"temperature": 0},
        }
        start = time.perf_counter()
        try:
            r = httpx.post(f"{self.base_url}/api/generate", json=payload, timeout=self.timeout_s)
        except httpx.TransportError as e:
            raise ConnectorUnavailable(f"Ollama unreachable at {self.base_url}: {e}") from e
        latency_ms = (time.perf_counter() - start) * 1000
        r.raise_for_status()
        d = r.json()
        eval_count = d.get("eval_count", 0)
        eval_s = d.get("eval_duration", 0) / NS
        prompt_s = d.get("prompt_eval_duration", 0) / NS
        metrics = {
            "load_ms": round(d.get("load_duration", 0) / 1e6, 1),
            "total_ms": round(d.get("total_duration", 0) / 1e6, 1),
            "tokens_per_s": round(eval_count / eval_s, 2) if eval_s else None,
            "prompt_tokens_per_s": round(d.get("prompt_eval_count", 0) / prompt_s, 2) if prompt_s else None,
        }
        return Completion(
            text=d.get("response", ""),
            latency_ms=round(latency_ms, 1),
            prompt_tokens=d.get("prompt_eval_count", 0),
            completion_tokens=eval_count,
            metrics=metrics,
        )
