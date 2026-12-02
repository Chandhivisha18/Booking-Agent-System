import pytest
from fastapi.testclient import TestClient

from backend.api.routes import router
from backend.main import app
from backend.tools.availability import check_availability
from backend.tools.booking import book_slot
from backend.tools.booking_status import get_booking_status


client = TestClient(app)


def test_z_invalid_date_is_clear():
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        check_availability("2026/09/29", "10:00", 60, resource_id="BC1")


def test_z_invalid_time_is_clear():
    with pytest.raises(ValueError, match="HH:MM"):
        check_availability("2026-09-17", "25:00", 60, resource_id="BC1")


def test_z_invalid_duration_is_clear():
    with pytest.raises(ValueError, match="greater than zero"):
        check_availability("2026-09-17", "10:00", 0, resource_id="BC1")


def test_z_unknown_booking_is_clear():
    result = get_booking_status("UNKNOWN-BOOKING")
    assert result["success"] is False
    assert result["status"] == "not found"


def test_z_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_z_empty_message_is_rejected():
    response = client.post("/chat", json={"message": "   "})
    assert response.status_code == 422
    assert "empty" in response.text.lower() or "string" in response.text.lower()


def test_z_backend_failure_is_controlled(monkeypatch):
    monkeypatch.setattr(
        "backend.api.routes.run_agent",
        lambda message: (_ for _ in ()).throw(RuntimeError("Ollama down"))
    )

    response = client.post("/chat", json={"message": "hello"})
    assert response.status_code == 503
    assert "currently unavailable" in response.text
    assert "traceback" not in response.text.lower()
