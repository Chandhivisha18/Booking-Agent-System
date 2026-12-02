import pytest

from backend.tools.booking_status import (
    get_booking_status
)


# ============================================================
# 1. Existing confirmed booking
# ============================================================

def test_confirmed_booking():

    result = get_booking_status(
        "BKG1001"
    )

    assert result["success"] is True

    assert result["booking_id"] == "BKG1001"

    assert result["status"] == "confirmed"

    assert result["resource_id"] == "BC1"

    assert result["resource_name"] == "Badminton Court 1"

    assert result["booking_date"] == "2026-09-08"

    assert result["start_time"] == "18:00"

    assert result["end_time"] == "19:00"

    # BKG1001 currently has ₹0.00 stored
    # in the database.
    assert result["total_price"] == 0.0


# ============================================================
# 2. Existing cancelled booking
# ============================================================

def test_cancelled_booking():

    result = get_booking_status(
        "BKG1003"
    )

    assert result["success"] is True

    assert result["booking_id"] == "BKG1003"

    assert result["status"] == "cancelled"

    assert result["resource_id"] == "TC1"

    assert result["resource_name"] == "Tennis Court 1"


# ============================================================
# 3. Booking does not exist
# ============================================================

def test_booking_not_found():

    result = get_booking_status(
        "BKG9999"
    )

    assert result["success"] is False

    assert result["status"] == "not found"

    assert result["booking_id"] == "BKG9999"


# ============================================================
# 4. Empty booking ID
# ============================================================

def test_empty_booking_id():

    with pytest.raises(ValueError):

        get_booking_status("")


# ============================================================
# 5. None booking ID
# ============================================================

def test_none_booking_id():

    with pytest.raises(ValueError):

        get_booking_status(None)