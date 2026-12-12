# PromptLens

[![CI](https://github.com/mandira0002/promptlens/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mandira0002/promptlens/actions/workflows/ci.yml)

Benchmark cloud LLMs against small on-device models (Raspberry Pi) on quality, latency and cost.

![PromptLens demo: Pi vs cloud scores, Pi temperature, and one question both models answered](docs/demo/promptlens-demo.gif)

▶️ **[Watch the full 90-second demo (MP4)](docs/demo/promptlens-demo.mp4)** · [dashboard screenshot](docs/dashboard.png)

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
pip install -r requirements-dev.txt   # app + pytest + ruff
cp .env.example .env              # optional: set OPENAI_API_KEY, DATABASE_URL
python seed.py                    # loads the sample "edge-basics" suite
uvicorn app.main:app --reload     # API docs at http://localhost:8000/docs
pytest -q && ruff check .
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

## Dashboard

Open `http://localhost:8000/dashboard` (latest run) or `/dashboard?run_id=N`. It shows per-model score,
p50/p95 latency, tokens/s, cost per 1,000 prompts, a quality-vs-cost scatter, Pi temperature and memory
for each prompt, and every answer with pass/fail.

## Pi device metrics

Set `PI_SSH_HOST=user@pi-host` (key-based SSH) and every on-device call samples the Pi's CPU %, memory used and
SoC temperature every 0.5 s over SSH. Nothing is installed on the Pi. Results store min/avg/peak values; run
summaries show average CPU and peak temperature and memory.

## Docker Compose (backend + dashboard + Postgres)

```bash
ssh -N -L 11434:localhost:11434 <user>@<pi-host>   # on the host, keep running
docker compose up --build                          # API + dashboard on http://localhost:8000
```

The backend reaches the tunnel through `host.docker.internal`. Without Docker, the backend falls back to SQLite.

### Pi metrics from Docker (dedicated SSH key)

The container never sees your personal SSH keys. It gets one key made only for PromptLens, plus the Pi's
host key, both mounted read-only:

```bash
ssh-keygen -t ed25519 -N '' -C promptlens-docker -f ~/.ssh/promptlens_pi
ssh-copy-id -i ~/.ssh/promptlens_pi.pub <user>@<pi-host>
ssh-keygen -F <pi-host> | grep -v '^#' > ~/.ssh/promptlens_pi_known_hosts
PI_SSH_HOST=<user>@<pi-host> docker compose up --build
```

Use `PI_SSH_KEY_FILE` / `PI_SSH_KNOWN_HOSTS_FILE` to point at other paths. Leave `PI_SSH_HOST` unset to turn
metrics off; the key files must still exist, since Compose mounts them.

To revoke it: delete the `promptlens-docker` line from `~/.ssh/authorized_keys` on the Pi, then
`rm ~/.ssh/promptlens_pi ~/.ssh/promptlens_pi.pub ~/.ssh/promptlens_pi_known_hosts` on your machine.

## Test suites

| Suite | Cases | What it checks | Scoring |
|---|---|---|---|
| `edge-basics` | 20 | sentiment and ticket classification, yes/no facts, log-to-JSON, one-sentence answers | exact match, JSON fields, keywords |
| `extraction-json` | 20 | pull fields from short emails, receipts, tickets and logs into JSON | JSON with per-field credit (types must match) |
| `grounded-qa` | 20 | answer only from a short passage | keywords; 4 open answers use the LLM judge |

`llm_judge` cases are graded by a cloud model (`JUDGE_MODEL`, default `gpt-4o-mini`) when `OPENAI_API_KEY`
is set. Without a key they are left unscored and excluded from averages.

## Results: Raspberry Pi 3B+ (qwen2.5:0.5b) vs cloud (gpt-4o-mini)

60 prompts, both models on the same run, Pi metrics on, `llm_judge` cases graded by gpt-4o-mini.
Cloud cost uses list prices of $0.15 / $0.60 per million input / output tokens.

| Suite | Model | Passed | Avg score | p50 latency | p95 latency | Tokens/s | USD / 1k prompts | Pi temp peak |
|---|---|---|---|---|---|---|---|---|
| edge-basics | Pi · qwen2.5:0.5b | 16/20 | 0.83 | 2.4 s | 10.0 s | 7.4 | $0 | 76.3 °C |
| | Cloud · gpt-4o-mini | 19/20 | 0.98 | 0.7 s | 1.4 s | — | $0.009 | — |
| extraction-json | Pi · qwen2.5:0.5b | 10/20 | 0.72 | 10.8 s | 13.6 s | 4.4 | $0 | 83.8 °C |
| | Cloud · gpt-4o-mini | 20/20 | 1.00 | 0.9 s | 1.1 s | — | $0.024 | — |
| grounded-qa | Pi · qwen2.5:0.5b | 18/20 | 0.93 | 7.4 s | 12.3 s | 4.3 | $0 | 84.4 °C |
| | Cloud · gpt-4o-mini | 20/20 | 1.00 | 0.7 s | 0.9 s | — | $0.014 | — |

Tokens/s is only measured on the Pi (Ollama reports it); cloud latency includes the network round trip.

### Where each wins

- **Cloud wins on quality and speed everywhere.** gpt-4o-mini passed 59/60 and answered in under 1.5 s;
  the Pi took 2–14 s per answer.
- **The gap is smallest on grounded Q&A** (0.93 vs 1.00): when the facts are in the prompt, the 0.5B model is
  nearly as good. That is the best fit for on-device use.
- **The gap is largest on JSON extraction** (0.72 vs 1.00): the Pi model returns valid JSON but writes numbers
  as strings (`"41"` instead of `41`) and sometimes copies the wrong span (`"plan": "Subscription plan Pro"`).
- **Yes/no facts are the Pi's other weakness:** it answered "Yes" to water boiling at 50 °C, a week having
  eight days, and a warranty covering water damage it excludes.
- **The Pi wins on cost and privacy:** $0 per prompt and no data leaves the device. The cloud is still cheap:
  about 1–2.5 cents per 1,000 prompts at these prompt sizes.
- **Heat is a real constraint:** sustained load pushes the Pi past 80 °C, well above the ~60 °C point where
  the 3B+ starts throttling. For these runs I let it cool below 70 °C between suites; a heatsink or fan is
  recommended.

Fixing a test case? Update `backend/seeds/*.json`, run `python seed.py`, then `POST /runs/{id}/rescore`.
