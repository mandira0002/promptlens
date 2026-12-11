from app.connectors import Completion, Connector


class EchoConnector(Connector):
    provider = "ollama"

    def generate(self, model, prompt):
        return Completion(text="yes", latency_ms=1.0, completion_tokens=1)


def test_suite_crud_and_run(client, monkeypatch):
    r = client.post("/suites", json={"name": "demo", "cases": [{"prompt": "Is 2 even?", "expected": "yes"}]})
    assert r.status_code == 201
    suite = r.json()
    assert client.post("/suites", json={"name": "demo"}).status_code == 409

    r = client.post(f"/suites/{suite['id']}/cases", json={"prompt": "Is 3 even?", "expected": "no"})
    assert r.status_code == 201
    assert len(client.get(f"/suites/{suite['id']}").json()["cases"]) == 2

    import app.engine as engine
    orig = engine.execute_run
    monkeypatch.setattr("app.api.runs.execute_run",
                        lambda db, run, mcs, **kw: orig(db, run, mcs, lambda p: EchoConnector()))

    r = client.post("/runs", json={"suite_id": suite["id"], "models": [{"provider": "ollama", "name": "qwen2.5:0.5b"}]})
    assert r.status_code == 202
    run = client.get(f"/runs/{r.json()['id']}").json()
    assert run["status"] == "done"
    assert [x["score"] for x in run["results"]] == [1.0, 0.0]
    assert run["summary"][0]["avg_score"] == 0.5

    assert client.delete(f"/suites/{suite['id']}").status_code == 204
    assert client.get(f"/suites/{suite['id']}").status_code == 404


def test_dashboard_empty_and_with_run(client, monkeypatch):
    assert "No runs yet" in client.get("/dashboard").text
    s = client.post("/suites", json={"name": "d", "cases": [{"prompt": "<b>Is 2 even?</b>", "expected": "yes"}]}).json()
    import app.engine as engine
    orig = engine.execute_run
    monkeypatch.setattr("app.api.runs.execute_run",
                        lambda db, run, mcs, **kw: orig(db, run, mcs, lambda p: EchoConnector()))
    client.post("/runs", json={"suite_id": s["id"], "models": [{"provider": "ollama", "name": "qwen2.5:0.5b"}]})
    html = client.get("/dashboard").text
    assert "Summary by model" in html and "ollama:qwen2.5:0.5b" in html
    assert "&lt;b&gt;Is 2 even?&lt;/b&gt;" in html  # prompts are escaped
    assert 'class="b ok">pass' in html
    assert client.get("/dashboard?run_id=999").status_code == 404
