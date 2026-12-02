from datetime import date, timedelta

from backend.agent.tools import (
    booking_tool,
    equipment_rental_tool,
    membership_tool
)

from backend.tools.availability import check_availability


def _find_available_weekday_booking_slot(
    resource_id="BC2",
    duration_minutes=60,
    max_days_ahead=30
):
    """
    Find a future weekday/time slot that is actually available.

    This keeps the tests independent of the date on which pytest is run.
    """

    today = date.today()

    candidate_times = [
        "06:00",
        "07:00",
        "08:00",
        "09:00",
        "10:00",
        "11:00",
        "12:00",
        "13:00",
        "14:00",
        "15:00",
        "16:00",
        "17:00",
    ]

    for days_ahead in range(1, max_days_ahead + 1):

        candidate_date = today + timedelta(days=days_ahead)

        # Skip Saturday and Sunday.
        if candidate_date.weekday() >= 5:
            continue

        for candidate_time in candidate_times:

            available_resources = check_availability(
                booking_date=candidate_date.isoformat(),
                start_time=candidate_time,
                duration_minutes=duration_minutes,
                resource_id=resource_id
            )

            if available_resources:
                return candidate_date, candidate_time

    raise AssertionError(
        f"Could not find an available weekday slot for "
        f"{resource_id} within {max_days_ahead} days."
    )


def test_agent_membership_tool_verifies_registered_phone():

    result = membership_tool({
        "phone": "9876543210"
    })

    assert result["success"] is True
    assert result["is_member"] is True


def test_agent_booking_rejects_unverified_member_claim():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC2",
        duration_minutes=60
    )

    result = booking_tool({
        "customer_phone": "9988776655",
        "resource_id": "BC2",
        "booking_date": booking_date.isoformat(),
        "start_time": start_time,
        "duration_minutes": 60,
        "is_member": True
    })

    assert result["success"] is False
    assert "verified" in result["error"].lower()


def test_agent_booking_rejects_customer_name_mismatch():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC2",
        duration_minutes=60
    )

    result = booking_tool({
        "customer_phone": "9876543210",
        "customer_name": "Wrong Name",
        "resource_id": "BC2",
        "booking_date": booking_date.isoformat(),
        "start_time": start_time,
        "duration_minutes": 60,
        "is_member": False
    })

    assert result["success"] is False
    assert result["customer_name_verified"] is False
    assert "does not match" in result["error"]


def test_agent_booking_accepts_registered_customer_name():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC2",
        duration_minutes=60
    )

    result = booking_tool({
        "customer_phone": "9876543210",
        "customer_name": "Arjun Mehta",
        "resource_id": "BC2",
        "booking_date": booking_date.isoformat(),
        "start_time": start_time,
        "duration_minutes": 60,
        "is_member": False
    })

    assert result["success"] is True

    from backend.database.models import Booking

    Booking.delete_by_id(result["booking_id"])


def test_agent_equipment_tool_is_connected():

    result = equipment_rental_tool({
        "booking_id": "BKG999999",
        "equipment_id": "EQ-FB",
        "quantity": 1
    })

    assert result["success"] is False
    assert result["status"] == "not found"