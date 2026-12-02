from backend.agent.tools import (
    waitlist_allocation_tool,
    waitlist_registration_tool,
    waitlist_status_tool
)


def test_waitlist_status_tool_returns_entries():
    result = waitlist_status_tool({
        "customer_phone": "9988776655"
    })

    assert result["success"] is True
    assert result["phone"] == "9988776655"
    assert isinstance(result["entries"], list)


def test_waitlist_registration_rejects_unknown_customer():
    result = waitlist_registration_tool({
        "customer_phone": "9999999999",
        "resource_id": "BC1",
        "booking_date": "2026-09-20",
        "start_time": "19:00",
        "duration_minutes": 60
    })

    assert result["success"] is False
    assert result["status"] == "not found"


def test_waitlist_allocation_has_no_booking_side_effect_for_empty_slot():
    result = waitlist_allocation_tool({
        "resource_id": "BC1",
        "booking_date": "2026-09-20",
        "start_time": "19:00"
    })

    assert result["success"] is True
    assert result["status"] == "no eligible entry"
