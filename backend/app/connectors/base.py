from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class ConnectorUnavailable(RuntimeError):
    """The provider cannot be used (missing API key, host unreachable, ...)."""


@dataclass
class Completion:
    text: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    # provider-specific timing / device data, e.g. tokens_per_s, load_ms
    metrics: dict = field(default_factory=dict)


class Connector(ABC):
    provider: str

    @abstractmethod
    def generate(self, model: str, prompt: str) -> Completion: ...
