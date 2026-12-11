"""Application settings, loaded from environment variables (and an optional .env file)."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./promptlens.db")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY") or None
    # Model that grades `llm_judge` cases (needs OPENAI_API_KEY; those cases stay unscored without it)
    judge_model: str = os.getenv("JUDGE_MODEL", "gpt-4o-mini")
    # Ollama on the Pi listens on localhost only; reach it through an SSH tunnel:
    #   ssh -N -L 11434:localhost:11434 mandiragutta@100.76.224.106
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    # SSH target for sampling Pi CPU/memory/temperature during runs, e.g. user@100.x.y.z (optional)
    pi_ssh_host: str | None = os.getenv("PI_SSH_HOST") or None
    # Optional dedicated key and known_hosts file for that login (used inside Docker)
    pi_ssh_key: str | None = os.getenv("PI_SSH_KEY") or None
    pi_ssh_known_hosts: str | None = os.getenv("PI_SSH_KNOWN_HOSTS") or None
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "300"))


settings = Settings()
