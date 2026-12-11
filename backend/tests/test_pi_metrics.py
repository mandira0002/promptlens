import contextlib

from app.engine import execute_run, percentile, summarize
from app.pi_metrics import Sample, aggregate, parse_block
from tests.test_engine import FakeConnector
from app.models import ModelConfig, Run, TestCase, TestSuite

BLOCK = [
    "cpu  100 0 100 700 100 0 0 0 0 0",
    "MemTotal:         927724 kB",
    "MemAvailable:     415724 kB",
    "55834",
]


def test_parse_block():
    s = parse_block(BLOCK)
    assert s.cpu_total == 1000 and s.cpu_idle == 800
    assert s.mem_used_mb == 500.0
    assert s.temp_c == 55.8


def test_aggregate_cpu_from_deltas():
    samples = [Sample(1000, 800, 400.0, 50.0), Sample(2000, 1300, 600.0, 60.0), Sample(3000, 1400, 500.0, 55.0)]
    a = aggregate(samples)
    # deltas: 1000 total / 500 idle -> 50%; 1000 / 100 -> 90%
    assert a["cpu_pct_avg"] == 70.0 and a["cpu_pct_peak"] == 90.0
    assert (a["mem_used_mb_min"], a["mem_used_mb_avg"], a["mem_used_mb_peak"]) == (400.0, 500.0, 600.0)
    assert a["temp_c_peak"] == 60.0
    assert aggregate([]) == {}


def test_percentile():
    assert percentile([], 50) is None
    assert percentile([5, 1, 3, 2, 4], 50) == 3
    assert percentile(list(range(1, 101)), 95) == 95


class FakeMonitor(contextlib.AbstractContextManager):
    def __exit__(self, *exc):
        return False

    def summary(self):
        return {"temp_c_peak": 61.2, "mem_used_mb_peak": 700.0, "cpu_pct_avg": 80.0}


def test_engine_attaches_device_metrics_only_for_ollama(db):
    suite = TestSuite(name="m", cases=[TestCase(prompt="p1", expected="yes")])
    local = ModelConfig(provider="ollama", name="q")
    cloud = ModelConfig(provider="openai", name="g", output_cost_per_mtok=1000.0)
    db.add_all([suite, local, cloud])
    db.commit()
    run = Run(suite_id=suite.id)
    db.add(run)
    db.commit()
    fake = FakeConnector({"p1": "yes"})
    execute_run(db, run, [local, cloud], lambda p: fake, monitor_factory=FakeMonitor)

    by = {r.model_config.provider: r for r in run.results}
    assert by["ollama"].device_metrics["temp_c_peak"] == 61.2
    assert "temp_c_peak" not in by["openai"].device_metrics
    s = {x["model"]: x for x in summarize(run)}
    assert s["ollama:q"]["temp_c_peak"] == 61.2 and s["ollama:q"]["passed"] == 1
    assert s["openai:g"]["cost_per_1k_prompts_usd"] == round(5 * 1000 / 1e6 * 1000, 4)


def test_ssh_command_with_dedicated_key():
    from app.pi_metrics import PiMonitor

    plain = PiMonitor("u@pi").ssh_command()
    assert "-i" not in plain and plain[-2] == "u@pi"
    cmd = PiMonitor("u@pi", key_path="/run/secrets/pi_key", known_hosts="/run/secrets/kh").ssh_command()
    assert cmd[cmd.index("-i") + 1] == "/run/secrets/pi_key"
    assert "IdentitiesOnly=yes" in cmd and "UserKnownHostsFile=/run/secrets/kh" in cmd
