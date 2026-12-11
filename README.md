# PromptLens

Benchmark cloud LLMs against small on-device models (Raspberry Pi) on quality, latency and cost.

**Status:** in active development (target: January 2027).

## Planned features

- Prompt test suites (classification, extraction, summarization, Q&A)
- Connectors for cloud LLM APIs and Ollama running on a Raspberry Pi 3B+
- Scoring: exact-match / rule-based checks plus LLM-as-judge
- Device metrics from the Pi: tokens/s, load time, memory, temperature
- Plotly dashboard comparing quality vs. latency vs. cost
- Docker Compose setup and CI

## Stack

FastAPI · SQLAlchemy · PostgreSQL · Plotly · Ollama
