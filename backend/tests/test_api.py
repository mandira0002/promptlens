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
