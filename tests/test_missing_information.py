from datetime import date

from backend.agent.planner import (
    missing_information_response,
    plan_message
)


def test_y_booking_reports_multiple_missing_fields():
    plan = plan_message("Book a badminton court.", today=date(2026, 9, 15))

    assert plan["status"] == "missing_information"
    assert "customer_phone" in plan["missing_fields"]
    assert "booking_date" in plan["missing_fields"]
    assert "start_time" in plan["missing_fields"]
    assert "duration_minutes" in plan["missing_fields"]
    assert "I can help with that" in missing_information_response(plan)


def test_y_cancel_requests_only_booking_id():
    plan = plan_message("Cancel my booking.")

    assert plan["missing_fields"] == ["booking_id"]
    assert missing_information_response(plan) == (
        "I can help with that. Could you share the booking ID?"
    )


def test_y_booking_with_all_fields_is_ready():
    plan = plan_message(
        "Book BC1 on 2026-09-17 at 10 AM for one hour for 9876543210."
    )

    assert plan["status"] == "ready"
    assert plan["missing_fields"] == []
