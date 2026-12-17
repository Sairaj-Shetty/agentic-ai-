import time

from fastapi.testclient import TestClient

from app.api import create_app
from app.db import ResearchSession, Task

QUESTION = "Compare SSRF and prompt injection defenses in AI research systems"


def wait(client, task_id):
    for _ in range(200):
        data = client.get(f"/research/{task_id}").json()
        if data["status"] in {"completed", "failed"}:
            assert data["status"] == "completed", data
            return data
        time.sleep(0.02)
    raise AssertionError("Task did not complete")


def test_end_to_end_api(config, sessions):
    app = create_app(config, sessions)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/research", json={"question": "short"}).status_code == 422
        assert client.get("/research/not-a-uuid").status_code == 422
        task_id = client.post("/research", json={"question": QUESTION}).json()["task_id"]
        wait(client, task_id)
        result = client.get(f"/research/{task_id}/results").json()
        assert result["findings"]
        assert client.get(f"/research/{task_id}/traces").json()
        assert len(client.get(f"/research/{task_id}/sources").json()) == 2
        assert client.get(f"/research/{task_id}/export?format=pdf").content.startswith(b"%PDF")
        assert "## Key findings" in client.get(f"/research/{task_id}/export").text
        assert client.get(f"/research/{task_id}/export?format=exe").status_code == 422
        assert client.post(f"/research/{task_id}/resume").status_code == 409
        child = client.post(
            f"/research/{task_id}/continue",
            json={"question": "Explain SSRF defenses and DNS rebinding limitations"},
        ).json()["task_id"]
        wait(client, child)
        comparison = client.get(f"/compare?left={task_id}&right={child}").json()
        assert comparison["shared_sources"]
        history = client.get("/research").json()
        assert history["total"] == 2
        assert (
            client.get(f"/research/{child}").json()["session_id"]
            == client.get(f"/research/{task_id}").json()["session_id"]
        )
        with sessions() as db:
            task = db.get(Task, child)
            assert task.parent_id == task_id
            assert task.state["context"]


def test_auth_and_settings(config, sessions):
    config.api_key = "test-key"
    with TestClient(create_app(config, sessions)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/settings").status_code == 401
        data = client.get("/settings", headers={"X-API-Key": "test-key"}).json()
        assert data["auth_enabled"]
        assert "test-key" not in str(data)


def test_rate_limit(config, sessions):
    config.requests_per_minute = 1
    with TestClient(create_app(config, sessions)) as client:
        assert client.get("/settings").status_code == 200
        assert client.get("/settings").status_code == 429


def test_recovery_of_queued_task(config, sessions):
    with sessions.begin() as db:
        db.add(ResearchSession(id="test-session"))
        db.flush()
        task = Task(question=QUESTION, session_id="test-session", mode="corpus")
        db.add(task)
        db.flush()
        task_id = task.id
    with TestClient(create_app(config, sessions)) as client:
        wait(client, task_id)
        assert client.get(f"/research/{task_id}/results").json()["findings"]


def test_body_limit(config, sessions):
    with TestClient(create_app(config, sessions)) as client:
        assert client.post("/research", content=b"a" * 17000).status_code == 413


def test_mode_validation(config):
    config.research_mode = "live"
    config.openai_api_key = ""
    config.tavily_api_key = ""
    try:
        config.validate_mode()
    except ValueError as exc:
        assert "requires" in str(exc)
    else:
        raise AssertionError("Missing keys must fail clearly")
