from datetime import date, timedelta

import pytest

from backend.tools.booking import book_slot
from backend.database.models import Booking
from backend.tools.availability import check_availability


# ============================================================
# TEST DATE/TIME HELPERS
# ============================================================

def _find_available_weekday_booking_slot(
    max_days_ahead,
    resource_id="BC2",
    duration_minutes=60
):
    """
    Find the first available weekday, non-peak booking slot
    within the allowed advance-booking window.

    The project's existing check_availability() function is
    used as the source of truth for slot availability.

    Returns:
        tuple[date, str]:
            (booking_date, start_time)
    """

    today = date.today()

    # Use normal weekday/non-peak times so the pricing tests
    # verify the base price without a peak surcharge.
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

    for days_ahead in range(
        1,
        max_days_ahead + 1
    ):

        candidate_date = (
            today + timedelta(days=days_ahead)
        )

        # Skip Saturday and Sunday because the project applies
        # the weekend surcharge to those days.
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
        f"Could not find an available weekday/non-peak "
        f"booking slot for {resource_id} within "
        f"{max_days_ahead} days."
    )


# ============================================================
# CLEANUP FIXTURE
# ============================================================
#
# Some tests create real bookings in PostgreSQL.
#
# After each test, remove only the bookings created by
# that test.
# ============================================================

@pytest.fixture
def cleanup_test_bookings():

    created_booking_ids = []

    yield created_booking_ids

    for booking_id in created_booking_ids:

        booking = Booking.get_or_none(
            Booking.booking_id == booking_id
        )

        if booking is not None:
            booking.delete_instance()


# ============================================================
# 1. Successful booking
# ============================================================

def test_successful_booking(cleanup_test_bookings):

    # Find an actually available weekday/non-peak slot.
    #
    # This avoids depending on a particular database date/time
    # that may already contain another booking.
    booking_date, start_time = (
        _find_available_weekday_booking_slot(
            max_days_ahead=3
        )
    )

    result = book_slot(
        customer_phone="9876543210",
        resource_id="BC2",
        booking_date=booking_date.isoformat(),
        start_time=start_time,
        duration_minutes=60,
        is_member=False
    )

    cleanup_test_bookings.append(
        result["booking_id"]
    )

    assert result["success"] is True
    assert result["status"] == "confirmed"

    assert result["resource_id"] == "BC2"

    assert result["booking_date"] == (
        booking_date.isoformat()
    )

    assert result["start_time"] == start_time

    assert result["end_time"] == (
        f"{int(start_time[:2]) + 1:02d}:"
        f"{start_time[3:]}"
    )

    assert result["duration_minutes"] == 60

    assert result["total_price"] == 300.0


# ============================================================
# 2. Customer not found
# ============================================================

def test_customer_not_found(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="0000000000",
            resource_id="BC2",
            booking_date=(
                date.today() + timedelta(days=1)
            ).isoformat(),
            start_time="10:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 3. Resource not found
# ============================================================

def test_resource_not_found(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="INVALID",
            booking_date=(
                date.today() + timedelta(days=1)
            ).isoformat(),
            start_time="10:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 4. Invalid date
# ============================================================

def test_invalid_date(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="BC2",
            booking_date="07-10-2026",
            start_time="10:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 5. Invalid start time
# ============================================================

def test_invalid_start_time(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="BC2",
            booking_date=(
                date.today() + timedelta(days=1)
            ).isoformat(),
            start_time="25:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 6. Invalid duration
# ============================================================

def test_invalid_duration(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="BC2",
            booking_date=(
                date.today() + timedelta(days=1)
            ).isoformat(),
            start_time="10:00",
            duration_minutes="60",
            is_member=False
        )


# ============================================================
# 7. Negative duration
# ============================================================

def test_negative_duration(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="BC2",
            booking_date=(
                date.today() + timedelta(days=1)
            ).isoformat(),
            start_time="10:00",
            duration_minutes=-60,
            is_member=False
        )


# ============================================================
# 8. Unavailable slot
# ============================================================
#
# Existing official booking:
#
# FT1
# 2026-09-08
# 19:00 - 20:30
#
# We attempt:
#
# 19:00 - 20:00
#
# This overlaps the existing booking.
#
# IMPORTANT:
# This intentionally uses the seeded historical booking date.
# Do not make this date dynamic.
# ============================================================

def test_unavailable_slot(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="FT1",
            booking_date="2026-09-08",
            start_time="19:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 9. Outside opening hours
# ============================================================
#
# BC2 is open:
#
# 06:00 - 22:00
#
# Requested:
#
# 22:00 - 23:00
#
# Should fail.
# ============================================================

def test_outside_opening_hours(cleanup_test_bookings):

    with pytest.raises(ValueError):

        book_slot(
            customer_phone="9876543210",
            resource_id="BC2",
            booking_date=(
                date.today() + timedelta(days=1)
            ).isoformat(),
            start_time="22:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 10. Member booking price
# ============================================================
#
# Use a weekday/non-peak slot so the test specifically
# verifies the membership discount without a weekend or
# peak-period surcharge.
#
# BC2:
# Base price = INR 300
#
# Member discount:
# 15% of INR 300 = INR 45
#
# Final:
# INR 300 - INR 45 = INR 255
# ============================================================

def test_member_booking_price(cleanup_test_bookings):

    # Member bookings can be up to 7 days ahead.
    #
    # Find an actually available weekday/non-peak slot
    # within that window.
    booking_date, start_time = (
        _find_available_weekday_booking_slot(
            max_days_ahead=7
        )
    )

    result = book_slot(
        customer_phone="9876543210",
        resource_id="BC2",
        booking_date=booking_date.isoformat(),
        start_time=start_time,
        duration_minutes=60,
        is_member=True
    )

    cleanup_test_bookings.append(
        result["booking_id"]
    )

    assert result["success"] is True

    assert result["status"] == "confirmed"

    assert result["resource_id"] == "BC2"

    assert result["booking_date"] == (
        booking_date.isoformat()
    )

    assert result["total_price"] == 255.0