"""Run a test suite against one or more models and store a Result per (case, model)."""
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.connectors import Connector, ConnectorUnavailable, get_connector
from app.models import ModelConfig, Result, Run, TestSuite
from app.scoring import score


def cost_usd(mc: ModelConfig, prompt_tokens: int, completion_tokens: int) -> float:
    return round(
        prompt_tokens * mc.input_cost_per_mtok / 1e6 + completion_tokens * mc.output_cost_per_mtok / 1e6, 8
    )


def execute_run(
    db: Session,
    run: Run,
    model_configs: list[ModelConfig],
    connector_factory: Callable[[str], Connector] = get_connector,
) -> Run:
    suite = db.get(TestSuite, run.suite_id)
    run.status = "running"
    db.commit()
    try:
        for mc in model_configs:
            connector = connector_factory(mc.provider)
            for case in suite.cases:
                result = Result(run_id=run.id, test_case_id=case.id, model_config_id=mc.id)
                try:
                    c = connector.generate(mc.name, case.prompt)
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
                    result.score = score(case.scoring_method, c.text, case.expected)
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
        out.append(
            {
                "model": f"{mc.provider}:{mc.name}",
                "cases": len(results),
                "errors": len(results) - len(ok),
                "avg_score": round(sum(scored) / len(scored), 3) if scored else None,
                "avg_latency_ms": round(sum(r.latency_ms for r in ok) / len(ok), 1) if ok else None,
                "avg_tokens_per_s": round(sum(tps) / len(tps), 2) if tps else None,
                "total_cost_usd": round(sum(r.cost_usd for r in ok), 6),
            }
        )
    return out
