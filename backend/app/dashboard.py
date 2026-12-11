"""Server-rendered dashboard: one HTML page per run, Plotly charts via CDN. No frontend build step."""
from html import escape

import plotly.graph_objects as go
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from plotly.offline import get_plotlyjs_version
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.engine import summarize
from app.models import Run, TestCase, TestSuite

router = APIRouter(tags=["dashboard"])

STYLE = """
body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f8fafc;color:#0f172a}
header{background:#0f172a;color:#fff;padding:18px 28px;display:flex;align-items:baseline;gap:18px;flex-wrap:wrap}
header h1{margin:0;font-size:20px}
header span{color:#94a3b8;font-size:13px}
header a{color:#cbd5e1;text-decoration:none;margin-right:6px;font-size:13px}
header a.on{color:#fff;font-weight:600;text-decoration:underline}
main{padding:20px 28px;max-width:1400px;margin:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:16px}
.card{min-width:0;overflow:hidden;background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:8px}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}
th,td{border-bottom:1px solid #e2e8f0;padding:7px 9px;text-align:left;vertical-align:top}
th{background:#f1f5f9;font-weight:600}
td.p{max-width:380px}
pre{margin:0;white-space:pre-wrap;font-size:12px;max-width:380px}
h2{font-size:16px;margin:26px 0 10px}
.b{padding:2px 8px;border-radius:10px;font-size:12px;font-weight:600}
.ok{background:#dcfce7;color:#166534}
.bad{background:#fee2e2;color:#991b1b}
.part{background:#fef9c3;color:#854d0e}
.err,.na{background:#e2e8f0;color:#334155}
"""

PALETTE = ["#2563eb", "#f97316", "#10b981", "#a855f7", "#ef4444", "#0ea5e9"]
LAYOUT = dict(
    template="plotly_white", height=320, margin=dict(l=50, r=20, t=50, b=40),
    font=dict(family="-apple-system, Segoe UI, Roboto, sans-serif", size=12), showlegend=False,
)


def _fig_html(fig: go.Figure) -> str:
    layout = go.Layout(**LAYOUT)
    own = fig.layout.to_plotly_json()
    own.pop("template", None)
    layout.update(own)  # per-chart settings win over the defaults
    fig.layout = layout
    return fig.to_html(full_html=False, include_plotlyjs=False,
                       default_width="100%", config={"displayModeBar": False, "responsive": True})


def _fmt(v, suffix="", digits=2):
    if v is None:
        return "—"
    return f"{v:,.{digits}f}{suffix}" if isinstance(v, float) else f"{v}{suffix}"


def build_charts(summary: list[dict], results: list, cases: dict[int, TestCase]) -> list[str]:
    ok = [s for s in summary if s["avg_score"] is not None]
    names = [s["model"] for s in ok]
    colors = PALETTE[: len(names)] or PALETTE
    figs = []

    f = go.Figure(go.Bar(x=names, y=[s["avg_score"] for s in ok], marker_color=colors,
                         text=[f'{s["passed"]}/{s["cases"]} passed' for s in ok], textposition="outside"))
    f.update_layout(title="Average score (0–1)", yaxis_range=[0, 1.15])
    figs.append(f)

    f = go.Figure([
        go.Bar(name="p50", x=names, y=[(s["p50_latency_ms"] or 0) / 1000 for s in ok], marker_color="#93c5fd"),
        go.Bar(name="p95", x=names, y=[(s["p95_latency_ms"] or 0) / 1000 for s in ok], marker_color="#1d4ed8"),
    ])
    f.update_layout(title="Latency per prompt (s): p50 vs p95", barmode="group")
    f.update_layout(showlegend=True)
    figs.append(f)

    f = go.Figure(go.Bar(x=names, y=[s["avg_tokens_per_s"] or 0 for s in ok], marker_color=colors))
    f.update_layout(title="Generation speed (tokens/s)")
    figs.append(f)

    costs = [s["cost_per_1k_prompts_usd"] or 0 for s in ok]
    xmax = max(costs, default=0) or 1
    f = go.Figure(go.Scatter(
        x=costs, y=[s["avg_score"] for s in ok],
        mode="markers+text", text=names, textposition="top right", cliponaxis=False,
        marker=dict(size=16, color=colors),
    ))
    f.update_layout(title="Quality vs cost", xaxis_title="USD per 1,000 prompts", yaxis_title="avg score",
                    yaxis_range=[0, 1.15], xaxis_range=[-0.15 * xmax, 1.6 * xmax])
    figs.append(f)

    device = [r for r in results if r.device_metrics.get("temp_c_peak") is not None]
    if device:
        x = [f"#{r.test_case_id}" for r in device]
        f = go.Figure([
            go.Scatter(name="SoC temp peak (°C)", x=x, y=[r.device_metrics["temp_c_peak"] for r in device],
                       mode="lines+markers", line_color="#ef4444"),
            go.Scatter(name="Memory used peak (MB)", x=x, y=[r.device_metrics["mem_used_mb_peak"] for r in device],
                       mode="lines+markers", line_color="#2563eb", yaxis="y2"),
        ])
        f.update_layout(title=dict(text="Raspberry Pi during each prompt", y=0.97), showlegend=True,
                        xaxis_title="test case",
                        yaxis=dict(title="°C"), yaxis2=dict(title="MB", overlaying="y", side="right"),
                        legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"),
                        margin=dict(l=50, r=60, t=80, b=40))
        figs.append(f)

    return [_fig_html(fig) for fig in figs]


def render(run: Run, suite: TestSuite, runs: list[Run]) -> str:
    summary = summarize(run)
    cases = {c.id: c for c in suite.cases}
    charts = build_charts(summary, run.results, cases)
    plotly_version = get_plotlyjs_version()

    run_links = " ".join(
        f'<a class="{"on" if r.id == run.id else ""}" href="/dashboard?run_id={r.id}">#{r.id}</a>' for r in runs
    )
    srows = "".join(
        "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in (
            s["model"], f'{s["passed"]}/{s["cases"]}', _fmt(s["avg_score"]),
            _fmt(s["p50_latency_ms"] and s["p50_latency_ms"] / 1000, " s", 1),
            _fmt(s["p95_latency_ms"] and s["p95_latency_ms"] / 1000, " s", 1),
            _fmt(s["avg_tokens_per_s"], "", 1), _fmt(s["cost_per_1k_prompts_usd"], "", 4),
            _fmt(s["cpu_pct_avg"], " %", 0), _fmt(s["temp_c_peak"], " °C", 1),
            _fmt(s["mem_used_mb_peak"], " MB", 0), s["errors"],
        )) + "</tr>"
        for s in summary
    )
    rrows = []
    for r in run.results:
        c = cases.get(r.test_case_id)
        if r.error:
            verdict, cls = "error", "err"
        elif r.score is None:
            verdict, cls = "unscored", "na"
        elif r.score == 1.0:
            verdict, cls = "pass", "ok"
        elif r.score > 0:
            verdict, cls = f"{r.score:.2f}", "part"
        else:
            verdict, cls = "fail", "bad"
        rrows.append(
            f'<tr><td>#{r.test_case_id}</td><td>{escape(r.model_config.name)}</td>'
            f'<td class="p">{escape(c.prompt if c else "")}</td><td><code>{escape(c.expected if c else "")}</code></td>'
            f'<td><pre>{escape(r.error or r.response)}</pre></td><td><span class="b {cls}">{verdict}</span></td>'
            f'<td>{r.latency_ms / 1000:.1f} s</td></tr>'
        )

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PromptLens · run #{run.id}</title>
<script src="https://cdn.plot.ly/plotly-{plotly_version}.min.js" charset="utf-8"></script>
<style>{STYLE}</style></head><body>
<header><h1>PromptLens</h1><span>suite <b>{escape(suite.name)}</b> · run #{run.id} · {escape(run.status)} ·
{run.started_at:%Y-%m-%d %H:%M} UTC</span><nav>runs: {run_links}</nav></header>
<main>
<h2>Summary by model</h2>
<table><tr><th>Model</th><th>Passed</th><th>Avg score</th><th>p50 latency</th><th>p95 latency</th><th>Tokens/s</th>
<th>USD / 1k prompts</th><th>Pi CPU avg</th><th>Pi temp peak</th><th>Pi mem peak</th><th>Errors</th></tr>{srows}</table>
<div class="grid" style="margin-top:16px">{"".join(f'<div class="card">{c}</div>' for c in charts)}</div>
<h2>Per-case results</h2>
<table><tr><th>Case</th><th>Model</th><th>Prompt</th><th>Expected</th><th>Answer</th><th>Result</th><th>Latency</th></tr>
{"".join(rrows)}</table>
</main></body></html>"""


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(run_id: int | None = None, db: Session = Depends(get_db)):
    runs = db.scalars(select(Run).order_by(Run.id.desc())).all()
    if not runs:
        return HTMLResponse("<h1>PromptLens</h1><p>No runs yet. Start one with POST /runs.</p>")
    run = db.get(Run, run_id) if run_id else runs[0]
    if not run:
        raise HTTPException(404, "Run not found")
    return render(run, db.get(TestSuite, run.suite_id), runs)
