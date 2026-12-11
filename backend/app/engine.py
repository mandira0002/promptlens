"""Run a test suite against one or more models and store a Result per (case, model)."""
import contextlib
import math
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.connectors import Connector, ConnectorUnavailable, get_connector
from app.models import ModelConfig, Result, Run, TestCase, TestSuite
from app.pi_metrics import PiMonitor
from app.scoring import score

MonitorFactory = Callable[[], contextlib.AbstractContextManager]


def default_monitor_factory() -> MonitorFactory | None:
    host = settings.pi_ssh_host
    if not host:
        return None
    return lambda: PiMonitor(host, key_path=settings.pi_ssh_key, known_hosts=settings.pi_ssh_known_hosts)


def cost_usd(mc: ModelConfig, prompt_tokens: int, completion_tokens: int) -> float:
    return round(
        prompt_tokens * mc.input_cost_per_mtok / 1e6 + completion_tokens * mc.output_cost_per_mtok / 1e6, 8
    )


def execute_run(
    db: Session,
    run: Run,
    model_configs: list[ModelConfig],
    connector_factory: Callable[[str], Connector] = get_connector,
    monitor_factory: MonitorFactory | None = None,
) -> Run:
    """Device metrics are sampled only for on-device (ollama) models, when a monitor factory is given."""
    suite = db.get(TestSuite, run.suite_id)
    run.status = "running"
    db.commit()
    try:
        for mc in model_configs:
            connector = connector_factory(mc.provider)
            for case in suite.cases:
                result = Result(run_id=run.id, test_case_id=case.id, model_config_id=mc.id)
                monitor = monitor_factory() if monitor_factory and mc.provider == "ollama" else contextlib.nullcontext()
                try:
                    with monitor as mon:
                        c = connector.generate(mc.name, case.prompt)
                    if mon is not None:
                        c.metrics |= mon.summary()
                except ConnectorUnavailable as e:
                    result.error = str(e)  # e.g. no API key: record it, don't fail the run
                except Exception as e:  # keep the run going; record the failure
                    result.error = f"{type(e).__name__}: {e}"
                else:
                    result.response = c.text
                    result.latency_ms = c.latency_ms
                    result.prompt_tokens = c.prompt_tokens
                    result.completion_tokens = c.completion_tokens
                    result.cost_usd = cost_usd(mc, c.prompt_tokens, c.completion_tokens)
                    result.device_metrics = c.metrics
                    result.score = score(case.scoring_method, c.text, case.expected, prompt=case.prompt)
                db.add(result)
                db.commit()
        run.status = "done"
    except Exception:
        run.status = "failed"
        raise
    finally:
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    return run


def rescore_run(db: Session, run: Run) -> Run:
    """Re-apply current scorers (and expected answers) to a finished run's stored responses.
    Useful after fixing a test case or adding an OpenAI key for llm_judge cases."""
    for r in run.results:
        if r.error is None:
            case = db.get(TestCase, r.test_case_id)
            r.score = score(case.scoring_method, r.response, case.expected, prompt=case.prompt)
    db.commit()
    return run


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile."""
    if not values:
        return None
    v = sorted(values)
    return v[max(0, math.ceil(p / 100 * len(v)) - 1)]


def _peak(results: list[Result], key: str):
    vals = [r.device_metrics.get(key) for r in results if r.device_metrics.get(key) is not None]
    return max(vals) if vals else None


def _avg(results: list[Result], key: str):
    vals = [r.device_metrics.get(key) for r in results if r.device_metrics.get(key) is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def summarize(run: Run) -> list[dict]:
    """Per-model aggregates for a run."""
    by_model: dict[int, list[Result]] = {}
    for r in run.results:
        by_model.setdefault(r.model_config_id, []).append(r)
    out = []
    for results in by_model.values():
        ok = [r for r in results if r.error is None]
        scored = [r.score for r in ok if r.score is not None]
        tps = [r.device_metrics.get("tokens_per_s") for r in ok if r.device_metrics.get("tokens_per_s")]
        mc = results[0].model_config
        lat = [r.latency_ms for r in ok]
        cost = sum(r.cost_usd for r in ok)
        out.append(
            {
                "model": f"{mc.provider}:{mc.name}",
                "cases": len(results),
                "errors": len(results) - len(ok),
                "avg_score": round(sum(scored) / len(scored), 3) if scored else None,
                "passed": sum(1 for r in ok if r.score == 1.0),
                "avg_latency_ms": round(sum(lat) / len(lat), 1) if lat else None,
                "p50_latency_ms": percentile(lat, 50),
                "p95_latency_ms": percentile(lat, 95),
                "avg_tokens_per_s": round(sum(tps) / len(tps), 2) if tps else None,
                "total_cost_usd": round(cost, 6),
                "cost_per_1k_prompts_usd": round(cost / len(ok) * 1000, 4) if ok else None,
                "cpu_pct_avg": _avg(ok, "cpu_pct_avg"),
                "temp_c_peak": _peak(ok, "temp_c_peak"),
                "mem_used_mb_peak": _peak(ok, "mem_used_mb_peak"),
            }
        )
    return out
