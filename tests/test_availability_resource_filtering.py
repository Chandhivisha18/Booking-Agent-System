from datetime import date

from backend.database.models import Booking
from backend.agent.planner import plan_message, planner_tool_arguments
from backend.agent.tools import availability_tool


def test_badminton_60_minute_request_uses_only_badminton_type():
    plan = plan_message(
        "Is badminton available tomorrow at 6 PM for 1 hour.",
        today=date(2026, 9, 15)
    )

    arguments = planner_tool_arguments(plan)
    assert arguments["resource_type"] == "badminton"
    assert arguments["resource_id"] is None

    result = availability_tool(arguments)
    assert result["success"] is True
    assert all(
        resource["type"] == "badminton"
        for resource in result["resources"]
    )


def test_football_30_minute_request_applies_football_rule_only():
    result = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "10:00",
        "duration_minutes": 30,
        "resource_type": "football"
    })

    assert result["success"] is False
    assert "minimum booking duration" in result["error"]
    assert "Football" in result["error"]


def test_multipurpose_60_minute_request_rejects_indoor_only():
    result = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "10:00",
        "duration_minutes": 60,
        "resource_type": "indoor"
    })

    assert result["success"] is False
    assert "Multipurpose" in result["error"]


def test_badminton_result_does_not_contain_multipurpose_room():
    result = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "10:00",
        "duration_minutes": 60,
        "resource_type": "badminton"
    })

    assert result["success"] is True
    assert all(
        resource["resource_id"] in {"BC1", "BC2"}
        for resource in result["resources"]
    )


def test_reported_badminton_slot_is_blocked_by_confirmed_bookings():
    rows = list(
        Booking.select()
        .where(Booking.booking_date == date(2026, 9, 17))
    )
    confirmed_resources = {
        row.resource.resource_id
        for row in rows
        if row.status == "confirmed"
        and row.start_time.hour == 18
        and row.end_time.hour == 19
    }

    assert {"BC1", "BC2"}.issubset(confirmed_resources)

    result = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "18:00",
        "duration_minutes": 60,
        "resource_type": "badminton"
    })

    assert result["success"] is True
    assert result["resources"] == []