from datetime import date, datetime, timedelta

import pytest

from backend.tools.booking import book_slot
from backend.tools.cancellation import cancel_booking
from backend.database.models import Booking


# ============================================================
# Cleanup helper
# ============================================================

@pytest.fixture
def cleanup_bookings():

    created_booking_ids = []

    yield created_booking_ids

    for booking_id in created_booking_ids:

        booking = Booking.get_or_none(
            Booking.booking_id == booking_id
        )

        if booking is not None:
            booking.delete_instance()


# ============================================================
# 1. Booking Not Found
# ============================================================

def test_booking_not_found():

    result = cancel_booking(
        "BKG999999"
    )

    assert result["success"] is False

    assert result["status"] == "not found"

    assert result["booking_id"] == "BKG999999"


# ============================================================
# 2. Already Cancelled
#
# Existing booking:
#
# BKG1003
# status = cancelled
# ============================================================

def test_already_cancelled():

    result = cancel_booking(
        "BKG1003"
    )

    assert result["success"] is False

    assert result["status"] == "cancelled"

    assert result["booking_id"] == "BKG1003"

    assert "already cancelled" in result["message"]


# ============================================================
# 3. Cancellation Allowed
#
# Uses the shared isolated_booking fixture.
#
# The test intentionally evaluates cancellation five hours
# before the booking.
# ============================================================

def test_cancellation_allowed(isolated_booking):

    result = isolated_booking()

    booking_id = result["booking_id"]

    booking_datetime = datetime.fromisoformat(
        f"{result['booking_date']} {result['start_time']}"
    )

    cancellation_result = cancel_booking(
        booking_id,
        current_datetime=booking_datetime - timedelta(hours=5)
    )

    assert cancellation_result["success"] is True

    assert cancellation_result["status"] == "cancelled"

    assert cancellation_result["booking_id"] == booking_id

    assert (
        cancellation_result["cancellation_allowed"]
        is True
    )

    assert (
        cancellation_result["hours_until_booking"]
        == 5.0
    )


# ============================================================
# 4. Cancellation Too Late
#
# Uses the shared isolated_booking fixture.
#
# The cancellation attempt happens 1.5 hours before the
# booking, which is less than the required two-hour window.
# ============================================================

def test_cancellation_too_late(isolated_booking):

    result = isolated_booking()

    booking_id = result["booking_id"]

    booking_datetime = datetime.fromisoformat(
        f"{result['booking_date']} {result['start_time']}"
    )

    cancellation_result = cancel_booking(
        booking_id,
        current_datetime=(
            booking_datetime
            - timedelta(hours=1, minutes=30)
        )
    )

    assert cancellation_result["success"] is False

    assert (
        cancellation_result["cancellation_allowed"]
        is False
    )

    assert (
        cancellation_result["hours_until_booking"]
        == 1.5
    )

    # Booking should still be confirmed
    assert cancellation_result["status"] == "confirmed"


# ============================================================
# 5. Valid Cancellation
#
# Create a booking one day from today at 18:00.
#
# Pretend the current time is 12:00 on that same date.
#
# Difference = 6 hours
# ============================================================

def test_valid_cancellation(
    cleanup_bookings
):

    booking_date = date.today() + timedelta(days=1)

    result = book_slot(
        customer_phone="9876543210",
        resource_id="BC2",
        booking_date=booking_date.isoformat(),
        start_time="18:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["success"] is True

    booking_id = result["booking_id"]

    cleanup_bookings.append(
        booking_id
    )

    cancellation_result = cancel_booking(
        booking_id,
        current_datetime=datetime(
            booking_date.year,
            booking_date.month,
            booking_date.day,
            12,
            0
        )
    )

    assert cancellation_result["success"] is True

    assert cancellation_result["status"] == "cancelled"

    assert (
        cancellation_result["booking_id"]
        == booking_id
    )

    # Verify database was actually updated
    booking = Booking.get_by_id(
        booking_id
    )

    assert booking.status == "cancelled"