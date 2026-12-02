from datetime import date, datetime, timedelta

import pytest

from backend.tools.booking import book_slot
from backend.tools.reschedule import reschedule_booking

from backend.database.models import Booking


# ==========================================
# Cleanup Created Bookings
# ==========================================

@pytest.fixture
def cleanup_bookings():

    created_booking_ids = []

    yield created_booking_ids

    for booking_id in created_booking_ids:

        Booking.delete_by_id(
            booking_id
        )


# ==========================================
# Test 1
# Booking Not Found
# ==========================================

def test_booking_not_found():

    result = reschedule_booking(

        "BKG999999",

        "2026-12-01",

        "15:00"
    )

    assert result["success"] is False

    assert result["status"] == "not found"


# ==========================================
# Test 2
# Already Cancelled
# ==========================================

def test_already_cancelled():

    result = reschedule_booking(

        "BKG1003",

        "2026-12-01",

        "15:00"
    )

    assert result["success"] is False

    assert result["status"] == "cancelled"

    assert (
        "cancelled"
        in result["message"].lower()
    )


# ==========================================
# Helper
# ==========================================

def create_test_booking(
    booking_date,
    start_time
):

    return book_slot(

        customer_phone="9876543210",

        resource_id="BC2",

        booking_date=booking_date,

        start_time=start_time,

        duration_minutes=60
    )


# ==========================================
# Test 3
# Rescheduling Too Late
# ==========================================

def test_rescheduling_too_late(isolated_booking):

    result = isolated_booking(
        target_times=("17:00",)
    )

    booking_id = result["booking_id"]

    booking_datetime = datetime.fromisoformat(
        f"{result['booking_date']} {result['start_time']}"
    )

    current_datetime = (
        booking_datetime
        - timedelta(hours=1)
    )

    result = reschedule_booking(

        booking_id,

        result["booking_date"],

        "17:00",

        current_datetime=current_datetime
    )

    assert result["success"] is False

    assert (
        result["reschedule_allowed"]
        is False
    )


# ==========================================
# Test 4
# Successful Reschedule
# ==========================================

def test_successful_reschedule(isolated_booking):

    result = isolated_booking(
        target_times=("17:00",)
    )

    booking_id = result["booking_id"]

    booking_datetime = datetime.fromisoformat(
        f"{result['booking_date']} {result['start_time']}"
    )

    current_datetime = (
        booking_datetime
        - timedelta(hours=5)
    )

    result = reschedule_booking(

        booking_id,

        result["booking_date"],

        "17:00",

        current_datetime=current_datetime
    )

    assert result["success"] is True

    assert result["status"] == "confirmed"

    assert (
        result["new_start_time"]
        == "17:00"
    )

    assert (
        result["rescheduled"]
        is True
    )

    # --------------------------------------
    # Verify Database
    # --------------------------------------

    booking = Booking.get_by_id(
        booking_id
    )

    assert (
        booking.start_time.strftime(
            "%H:%M"
        )
        == "17:00"
    )

    assert (
        booking.rescheduled
        is True
    )


# ==========================================
# Test 5
# Cannot Reschedule Twice
# ==========================================

def test_reschedule_only_once(
    cleanup_bookings
):

    booking_date = (
        date.today()
        + timedelta(days=1)
    ).isoformat()

    result = create_test_booking(

        booking_date,

        "15:00"
    )

    booking_id = result["booking_id"]

    cleanup_bookings.append(
        booking_id
    )

    current_datetime = datetime(
        date.today().year,
        date.today().month,
        date.today().day,
        10,
        0
    )

    # --------------------------------------
    # First Reschedule
    # --------------------------------------

    first_result = reschedule_booking(

        booking_id,

        booking_date,

        "17:00",

        current_datetime=current_datetime
    )

    assert (
        first_result["success"]
        is True
    )

    # --------------------------------------
    # Second Reschedule
    # --------------------------------------

    second_result = reschedule_booking(

        booking_id,

        booking_date,

        "19:00",

        current_datetime=current_datetime
    )

    assert (
        second_result["success"]
        is False
    )

    assert (
        "already been rescheduled"
        in second_result["message"]
    )


# ==========================================
# Test 6
# Own Booking Must Be Ignored
# ==========================================

def test_reschedule_excludes_current_booking(
    cleanup_bookings
):

    booking_date = (
        date.today()
        + timedelta(days=1)
    ).isoformat()

    result = create_test_booking(

        booking_date,

        "15:00"
    )

    booking_id = result["booking_id"]

    cleanup_bookings.append(
        booking_id
    )

    current_datetime = datetime(
        date.today().year,
        date.today().month,
        date.today().day,
        10,
        0
    )

    # Move the booking to its own
    # current slot.
    #
    # The availability system must
    # ignore this booking itself.

    result = reschedule_booking(

        booking_id,

        booking_date,

        "15:00",

        current_datetime=current_datetime
    )

    assert result["success"] is True

    assert (
        result["new_start_time"]
        == "15:00"
    )