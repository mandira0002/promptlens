from app.connectors.base import Completion, Connector, ConnectorUnavailable
from app.connectors.ollama import OllamaConnector
from app.connectors.openai_connector import OpenAIConnector


def get_connector(provider: str) -> Connector:
    if provider == "ollama":
        return OllamaConnector()
    if provider == "openai":
        return OpenAIConnector()
    raise ValueError(f"Unknown provider: {provider}")


__all__ = ["Completion", "Connector", "ConnectorUnavailable", "OllamaConnector", "OpenAIConnector", "get_connector"]
