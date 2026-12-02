import pytest

from backend.tools.availability import check_availability


# ============================================================
# 1. Available football slot
# FT1 = Football Turf A
# Existing booking: 19:00 - 20:30
# Requested: 10:00 - 11:00
# ============================================================

def test_available_slot():
    result = check_availability(
        booking_date="2026-09-08",
        start_time="10:00",
        duration_minutes=60,
        resource_type="football"
    )

    assert len(result) == 1
    assert result[0]["resource_id"] == "FT1"


# ============================================================
# 2. Completely overlapping football booking
# Existing: 19:00 - 20:30
# Requested: 19:00 - 20:00
# ============================================================

def test_completely_overlapping():
    result = check_availability(
        booking_date="2026-09-08",
        start_time="19:00",
        duration_minutes=60,
        resource_type="football"
    )

    assert result == []


# ============================================================
# 3. Partial overlap before football booking
# Existing: 19:00 - 20:30
# Requested: 18:00 - 20:00
# ============================================================

def test_partial_overlap_before():
    result = check_availability(
        booking_date="2026-09-08",
        start_time="18:00",
        duration_minutes=120,
        resource_type="football"
    )

    assert result == []


# ============================================================
# 4. Partial overlap after football booking
# Existing: 19:00 - 20:30
# Requested: 20:00 - 21:00
# ============================================================

def test_partial_overlap_after():
    result = check_availability(
        booking_date="2026-09-08",
        start_time="20:00",
        duration_minutes=60,
        resource_type="football"
    )

    assert result == []


# ============================================================
# 5. Exact end/start boundary
# Existing: 19:00 - 20:30
# Requested: 20:30 - 21:30
#
# Existing booking ends exactly when new booking starts.
# Therefore it is available.
# ============================================================

def test_exact_end_start_boundary():
    result = check_availability(
        booking_date="2026-09-17",
        start_time="20:30",
        duration_minutes=60,
        resource_type="football"
    )

    assert len(result) == 1
    assert result[0]["resource_id"] == "FT1"


# ============================================================
# 6. Slot after existing football booking
# Existing: 19:00 - 20:30
# Requested: 21:00 - 22:00
# ============================================================

def test_slot_after_existing_booking():
    result = check_availability(
        booking_date="2026-09-08",
        start_time="21:00",
        duration_minutes=60,
        resource_type="football"
    )

    assert len(result) == 1
    assert result[0]["resource_id"] == "FT1"


# ============================================================
# 7. Outside opening hours
# FT1 opening hours: 06:00 - 23:00
# Requested: 23:00 - 00:00
# ============================================================

def test_outside_opening_hours():
    with pytest.raises(ValueError):
        check_availability(
            booking_date="2026-09-08",
            start_time="23:00",
            duration_minutes=60,
            resource_type="football"
        )


# ============================================================
# 8. Invalid resource
# ============================================================

def test_invalid_resource():
    with pytest.raises(ValueError):
        check_availability(
            booking_date="2026-09-08",
            start_time="10:00",
            duration_minutes=60,
            resource_id="INVALID_RESOURCE"
        )


# ============================================================
# 9. Invalid date
# ============================================================

def test_invalid_date():
    with pytest.raises(ValueError):
        check_availability(
            booking_date="08-09-2026",
            start_time="10:00",
            duration_minutes=60,
            resource_type="football"
        )


# ============================================================
# 10. Invalid start time
# ============================================================

def test_invalid_start_time():
    with pytest.raises(ValueError):
        check_availability(
            booking_date="2026-09-08",
            start_time="25:00",
            duration_minutes=60,
            resource_type="football"
        )


# ============================================================
# 11. Invalid duration - non integer
# ============================================================

def test_invalid_duration():
    with pytest.raises(ValueError):
        check_availability(
            booking_date="2026-09-08",
            start_time="10:00",
            duration_minutes="60",
            resource_type="football"
        )


# ============================================================
# 12. Invalid duration - negative
# ============================================================

def test_negative_duration():
    with pytest.raises(ValueError):
        check_availability(
            booking_date="2026-09-08",
            start_time="10:00",
            duration_minutes=-60,
            resource_type="football"
        )


# ============================================================
# 13. Badminton has two resources
# BC1 and BC2
#
# On 2026-09-08, BC1 has BKG1001 from 18:00 - 19:00.
# BC2 has no booking on this date.
#
# Therefore 18:00 - 19:00 should return BC2.
# ============================================================

def test_badminton_multiple_resources():
    result = check_availability(
        booking_date="2026-09-08",
        start_time="18:00",
        duration_minutes=60,
        resource_type="badminton"
    )

    resource_ids = [resource["resource_id"] for resource in result]

    assert "BC1" not in resource_ids
    assert "BC2" in resource_ids


# ============================================================
# 14. Cancelled tennis booking does not block availability
#
# BKG1003:
# TC1
# 2026-09-09
# 07:00 - 08:00
# status = cancelled
#
# Therefore TC1 should still be available.
# ============================================================

def test_cancelled_booking_does_not_block_slot():
    result = check_availability(
        booking_date="2026-09-09",
        start_time="07:00",
        duration_minutes=60,
        resource_type="tennis"
    )

    assert len(result) == 1
    assert result[0]["resource_id"] == "TC1"