"""Application settings, loaded from environment variables (and an optional .env file)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./promptlens.db")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY") or None
    # Ollama on the Pi listens on localhost only; reach it through an SSH tunnel:
    #   ssh -N -L 11434:localhost:11434 mandiragutta@100.76.224.106
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "300"))


settings = Settings()
