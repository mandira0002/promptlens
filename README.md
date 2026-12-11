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

## Running locally (backend)

```bash
cd backend
python3.12 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # optional: set OPENAI_API_KEY, DATABASE_URL
python seed.py                    # loads the sample "edge-basics" suite
uvicorn app.main:app --reload     # API docs at http://localhost:8000/docs
pytest -q
```

Ollama on the Pi only listens on localhost, so reach it through an SSH tunnel
(the default `OLLAMA_URL` is `http://localhost:11434`):

```bash
ssh -N -L 11434:localhost:11434 <user>@<pi-host>
```

Start a run:

```bash
curl -X POST localhost:8000/runs -H 'content-type: application/json' \
  -d '{"suite_id": 1, "models": [{"provider": "ollama", "name": "qwen2.5:0.5b"}]}'
curl localhost:8000/runs/1
```

## First results: Raspberry Pi 3B+, qwen2.5:0.5b, `edge-basics` suite (10 cases)

| Avg score | Avg latency | Avg tokens/s | Cost |
|---|---|---|---|
| 0.80 | 7.8 s (≈5.4 s excluding a 24 s cold model load) | 7.2 | $0 |

Misses: classified a shipping ticket as "billing", and answered "Yes" to "Is water boiling at 50 °C at sea level?".
