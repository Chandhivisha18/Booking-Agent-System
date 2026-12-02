from datetime import date, timedelta

import pytest

from backend.agent.planner import plan_message
from backend.agent.tools import booking_tool
from backend.database.models import Booking
from backend.tools.availability import check_availability
from backend.tools.customer import (
    validate_phone,
    get_customer,
    get_customer_bookings,
    normalize_phone_number,
    normalize_customer_name
)


# ============================================================
# Test Helpers
# ============================================================

def _find_available_weekday_booking_slot(
    resource_id="BC1",
    duration_minutes=60,
    max_days_ahead=30
):
    """
    Find a future weekday/time slot that is actually available.

    The helper prevents tests from becoming invalid when the current
    calendar date moves beyond a hard-coded test date.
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


# ============================================================
# Phone Validation Tests
# ============================================================

def test_valid_phone():

    result = validate_phone("9876543210")

    assert result == "9876543210"


def test_phone_with_non_digits():

    with pytest.raises(ValueError):
        validate_phone("98765abc10")


def test_phone_wrong_length():

    with pytest.raises(ValueError):
        validate_phone("987654321")


def test_empty_phone():

    with pytest.raises(ValueError):
        validate_phone("")


def test_none_phone():

    with pytest.raises(ValueError):
        validate_phone(None)


# ============================================================
# Customer Lookup Tests
# ============================================================

def test_customer_found():

    result = get_customer("9876543210")

    assert result["success"] is True
    assert result["status"] == "found"
    assert result["phone"] == "9876543210"


def test_customer_not_found():

    result = get_customer("9999999999")

    assert result["success"] is False
    assert result["status"] == "not found"


def test_phone_numbers_are_normalized_for_lookup_and_validation():

    assert normalize_phone_number("+91 9871234560") == "9871234560"
    assert normalize_phone_number("987-123-4560") == "9871234560"
    assert normalize_phone_number("  987 123 4560  ") == "9871234560"
    assert validate_phone("+91 9871234560") == "9871234560"

    result = get_customer("+91 9871234560")

    assert result["success"] is True
    assert result["name"] == "Karan Malhotra"


def test_customer_name_matches_after_normalization():

    assert normalize_customer_name(
        "  karan   malhotra  "
    ) == "karan malhotra"

    assert normalize_customer_name(
        "KARAN    MALHOTRA"
    ) == "KARAN MALHOTRA"

    assert normalize_customer_name(
        " karan malhotra "
    ) == "karan malhotra"


def test_valid_phone_and_matching_name_succeeds():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC1",
        duration_minutes=60
    )

    plan = plan_message(
        f"Book BC1 on {booking_date.isoformat()} at "
        f"{start_time} for 1 hour. "
        "My phone number is 9871234560 and my name is Karan Malhotra."
    )

    assert plan["entities"]["customer_phone"] == "9871234560"
    assert plan["entities"]["customer_name"] == "Karan Malhotra"

    result = booking_tool(plan["entities"])

    assert result["success"] is True
    assert result["status"] == "confirmed"

    Booking.delete().where(
        Booking.booking_id == result["booking_id"]
    ).execute()


def test_name_with_extra_spaces_and_wrong_capitalization_still_matches():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC1",
        duration_minutes=60
    )

    plan = plan_message(
        f"Book BC1 on {booking_date.isoformat()} at "
        f"{start_time} for 1 hour. "
        "My phone number is 9871234560 and my name is   "
        "karan   malhotra."
    )

    assert plan["entities"]["customer_name"] == "karan malhotra"


def test_phone_with_spaces_hyphen_and_plus91_normalize_correctly():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC1",
        duration_minutes=60
    )

    booking_date_text = booking_date.isoformat()

    assert plan_message(
        f"Book BC1 on {booking_date_text} at {start_time} "
        "for 1 hour. My phone number is +91 987 123 4560 "
        "and my name is Karan Malhotra."
    )["entities"]["customer_phone"] == "9871234560"

    assert plan_message(
        f"Book BC1 on {booking_date_text} at {start_time} "
        "for 1 hour. My phone number is 987-123-4560 "
        "and my name is Karan Malhotra."
    )["entities"]["customer_phone"] == "9871234560"


def test_genuinely_incorrect_name_is_rejected():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC1",
        duration_minutes=60
    )

    plan = plan_message(
        f"Book BC1 on {booking_date.isoformat()} at "
        f"{start_time} for 1 hour. "
        "My phone number is 9871234560 and my name is Karan Sharma."
    )

    result = booking_tool(plan["entities"])

    assert result["success"] is False
    assert "does not match" in result["error"]


def test_wrong_phone_number_is_rejected():

    booking_date, start_time = _find_available_weekday_booking_slot(
        resource_id="BC1",
        duration_minutes=60
    )

    plan = plan_message(
        f"Book BC1 on {booking_date.isoformat()} at "
        f"{start_time} for 1 hour. "
        "My phone number is 9871234561 and my name is Karan Malhotra."
    )

    result = booking_tool(plan["entities"])

    assert result["success"] is False
    assert result["status"] == "not found"


# ============================================================
# Booking History Tests
# ============================================================

def test_customer_booking_history():

    result = get_customer_bookings("9876543210")

    assert result["success"] is True
    assert result["status"] == "found"
    assert result["customer_id"] is not None
    assert isinstance(result["bookings"], list)


def test_customer_booking_history_not_found():

    result = get_customer_bookings("9999999999")

    assert result["success"] is False
    assert result["status"] == "not found"
    assert result["bookings"] == []