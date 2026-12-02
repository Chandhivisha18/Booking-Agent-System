from fastapi.testclient import TestClient

from backend.agent.agent import run_agent
from backend.agent.session import session_store
from backend.main import app


client = TestClient(app)


def test_chat_and_reset_are_session_scoped():
    first = "planner-first"
    second = "planner-second"

    chat_response = client.post(
        "/chat",
        json={
            "session_id": first,
            "message": "Book BC1 tomorrow at 5 PM for one hour."
        }
    )

    assert chat_response.status_code == 200
    assert "phone" in chat_response.json()["response"].lower()
    assert session_store.snapshot(first).pending_operation == "book_slot"

    client.post(
        "/chat",
        json={
            "session_id": second,
            "message": "Book BC2 tomorrow at 6 PM for one hour."
        }
    )

    reset_response = client.post(
        "/reset",
        json={"session_id": first}
    )

    assert reset_response.status_code == 200
    assert session_store.snapshot(first).pending_operation is None
    assert session_store.snapshot(second).pending_operation == "book_slot"


def test_reset_without_body_is_safe():
    response = client.post("/reset")
    assert response.status_code == 200
    assert response.json()["status"] == "success"


def test_same_session_keeps_customer_details():
    session_id = "customer-memory"
    session_store.clear(session_id)
    session_store.get(session_id).entities.update({
        "customer_phone": "9871234560",
        "customer_name": "Karan Malhotra"
    })

    response = run_agent(
        "What phone number did I provide earlier?",
        session_id=session_id
    )

    assert "9871234560" in response
    assert "Karan Malhotra" not in response or "9871234560" in response


def test_reset_clears_customer_details_for_the_session():
    session_id = "reset-memory"
    session_store.get(session_id).entities.update({
        "customer_phone": "9871234560",
        "customer_name": "Karan Malhotra"
    })

    response = client.post(
        "/reset",
        json={"session_id": session_id}
    )

    assert response.status_code == 200
    assert session_store.snapshot(session_id).entities == {}


def test_new_session_does_not_inherit_previous_session_customer_details():
    previous = session_store.get("old-session")
    previous.entities.update({
        "customer_phone": "9871234560",
        "customer_name": "Karan Malhotra"
    })

    current = session_store.get("new-session")
    assert current.entities == {}
    assert current.entities.get("customer_phone") is None
    assert current.entities.get("customer_name") is None


def test_memory_questions_do_not_trigger_arbitrary_rag(monkeypatch):
    called = {"count": 0}

    def fail_if_called(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("memory questions must not hit the knowledge base")

    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        fail_if_called
    )

    response = run_agent(
        "What phone number did I provide earlier?",
        session_id="no-memory-session"
    )

    assert "I don’t have any customer details" in response
    assert called["count"] == 0


def test_same_date_availability_flow_uses_previous_booking_context():
    session_id = "same-date-agent-flow"
    session_store.clear(session_id)

    first_response = run_agent(
        "Book BC1 on 2026-09-17 at 6:00 PM for 1 hour.",
        session_id=session_id
    )
    second_response = run_agent(
        "Is BC1 available at 7:00 PM for 1 hour on the same date?",
        session_id=session_id
    )

    assert "customer phone" in first_response.lower()
    assert "2026-09-17" in second_response
    assert "19:00" in second_response
    assert "booking date" not in second_response.lower()


def test_chat_greeting_does_not_query_knowledge_base():
    response = run_agent("can we chat", session_id="chat-greeting")

    assert response
    assert "booking" in response.lower()


def test_greetings_vary_within_a_session():
    session_id = "varying-greetings"
    session_store.clear(session_id)

    first = run_agent("hii", session_id=session_id)
    second = run_agent("hello", session_id=session_id)
    third = run_agent("hey", session_id=session_id)

    assert len({first, second, third}) == 3
    assert all("booking" in response.lower() for response in (first, second, third))


def test_resource_catalog_handles_common_typo():
    response = run_agent(
        "I want the information about the available rsources",
        session_id="resource-catalog-typo"
    )

    assert "Available turf resources" in response
    assert "Tennis Court 1 (TC1)" in response


def test_reschedule_follow_up_uses_last_booking_id(monkeypatch):
    session_id = "reschedule-follow-up"
    session_store.clear(session_id)

    state = session_store.get(session_id)
    state.last_booking_id = "BKG-TEST123"
    state.entities = {"booking_id": "BKG-TEST123"}

    monkeypatch.setattr(
        "backend.agent.agent.dispatch_tool",
        lambda tool_name, arguments: {
            "success": True,
            "booking_id": "BKG-TEST123",
            "new_booking_date": "2026-09-18",
            "new_start_time": "14:00",
            "new_end_time": "16:00",
            "resource_id": "MR1",
            "total_price": 1600
        }
    )

    response = run_agent(
        "reschedule the multipurpose room 1 at 2.00 pm 18.09.2026 for 2 hours",
        session_id=session_id
    )

    assert "BKG-TEST123" in response
    assert "RESCHEDULED" in response
