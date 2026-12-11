# PromptLens

Benchmark cloud LLMs against small on-device models (Raspberry Pi) on quality, latency and cost.

![PromptLens dashboard: qwen2.5:0.5b on a Raspberry Pi 3B+](docs/dashboard.png)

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

## Results: Raspberry Pi 3B+, qwen2.5:0.5b (60 prompts, Pi metrics on)

| Suite | Passed | Avg score | p50 latency | p95 latency | Tokens/s | Pi CPU avg | Pi temp peak | Pi mem peak |
|---|---|---|---|---|---|---|---|---|
| edge-basics | 16/20 | 0.83 | 2.2 s | 6.2 s | 7.4 | 95 % | 69.3 °C | 850 MB |
| extraction-json | 12/20 | 0.77 | 10.1 s | 11.6 s | 4.7 | 99 % | 81.1 °C | 866 MB |
| grounded-qa | 15/16 scored | 0.94 | 6.3 s | 10.9 s | 4.8 | 99 % | 82.7 °C | 871 MB |

Cost is $0 for every on-device run. Findings:

- **Grounded answers are the strength** (0.94): when the facts are in the prompt, the 0.5B model rarely misses.
- **JSON extraction is the weak spot** (0.77): it nearly always returns valid JSON, but often writes numbers as
  strings (`"41"` instead of `41`) and sometimes copies the wrong span (`"plan": "Subscription plan Pro"`).
- **Yes/no facts are unreliable:** it answered "Yes" to both "Is water boiling at 50 °C at sea level?" and
  "Does a week have eight days?", and "Yes" to whether a warranty that excludes water damage covers it.
- **Heat:** sustained load pushes the SoC past 80 °C, well above the ~60 °C point where the Pi 3B+ starts
  throttling. The runner waits for the Pi to cool below 70 °C between suites; a heatsink or fan is recommended.
