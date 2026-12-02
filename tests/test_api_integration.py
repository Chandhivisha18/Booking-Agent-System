from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_ab3_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_ab4_reset():
    response = client.post("/reset")
    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_ab8_tool_or_agent_failures_return_controlled_http_error(monkeypatch):
    monkeypatch.setattr(
        "backend.api.routes.run_agent",
        lambda message: (_ for _ in ()).throw(RuntimeError("tool failed"))
    )

    response = client.post("/chat", json={"message": "test"})
    assert response.status_code == 503
    assert "try again shortly" in response.text
