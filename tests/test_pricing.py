import pytest

from backend.tools.pricing import calculate_price


# ============================================================
# 1. Normal weekday pricing
#
# Football = ₹1200/hour
# Monday-Friday
# 10:00 AM is outside peak hours
#
# 1200 × 1 hour = ₹1200
# ============================================================

def test_normal_weekday_price():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="10:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["hourly_rate"] == 1200.0
    assert result["duration_hours"] == 1.0
    assert result["base_price"] == 1200.0
    assert result["peak_period"] is False
    assert result["surcharge"] == 0.0
    assert result["discount"] == 0.0
    assert result["final_price"] == 1200.0


# ============================================================
# 2. Badminton pricing
#
# Badminton = ₹300/hour
# 2 hours = ₹600
# ============================================================

def test_badminton_price():
    result = calculate_price(
        resource_id="BC1",
        booking_date="2026-09-10",
        start_time="10:00",
        duration_minutes=120,
        is_member=False
    )

    assert result["hourly_rate"] == 300.0
    assert result["duration_hours"] == 2.0
    assert result["base_price"] == 600.0
    assert result["final_price"] == 600.0


# ============================================================
# 3. Tennis pricing
#
# Tennis = ₹500/hour
# 90 minutes = 1.5 hours
#
# 500 × 1.5 = ₹750
# ============================================================

def test_tennis_price():
    result = calculate_price(
        resource_id="TC1",
        booking_date="2026-09-10",
        start_time="10:00",
        duration_minutes=90,
        is_member=False
    )

    assert result["hourly_rate"] == 500.0
    assert result["duration_hours"] == 1.5
    assert result["base_price"] == 750.0
    assert result["final_price"] == 750.0


# ============================================================
# 4. Peak weekday pricing
#
# Weekday peak = 18:00 - 21:00
#
# Football:
# Base = ₹1200
# Surcharge = 10% of ₹1200 = ₹120
# Final = ₹1320
# ============================================================

def test_weekday_peak_surcharge():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="19:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["peak_period"] is True
    assert result["base_price"] == 1200.0
    assert result["surcharge_rate"] == 0.10
    assert result["surcharge"] == 120.0
    assert result["discount"] == 0.0
    assert result["final_price"] == 1320.0


# ============================================================
# 5. Before peak hours
#
# 17:00 is before the 18:00 peak start.
#
# No surcharge.
# ============================================================

def test_before_peak_hours():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="17:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["peak_period"] is False
    assert result["surcharge"] == 0.0
    assert result["final_price"] == 1200.0


# ============================================================
# 6. At peak start
#
# 18:00 is the beginning of peak hours.
# Therefore surcharge applies.
# ============================================================

def test_at_peak_start():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="18:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["peak_period"] is True
    assert result["surcharge"] == 120.0
    assert result["final_price"] == 1320.0


# ============================================================
# 7. At peak end
#
# 21:00 is the end of peak hours.
# Therefore 21:00 itself is outside peak.
# ============================================================

def test_at_peak_end():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="21:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["peak_period"] is False
    assert result["surcharge"] == 0.0
    assert result["final_price"] == 1200.0


# ============================================================
# 8. Weekend pricing
#
# Saturday = weekend
#
# Base = ₹1200
# 10% surcharge = ₹120
# Final = ₹1320
# ============================================================

def test_weekend_surcharge():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-12",
        start_time="10:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["peak_period"] is True
    assert result["base_price"] == 1200.0
    assert result["surcharge"] == 120.0
    assert result["final_price"] == 1320.0


# ============================================================
# 9. Sunday pricing
#
# Sunday is also weekend.
# ============================================================

def test_sunday_surcharge():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-13",
        start_time="10:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["peak_period"] is True
    assert result["surcharge"] == 120.0
    assert result["final_price"] == 1320.0


# ============================================================
# 10. Membership discount
#
# Weekday, outside peak.
#
# Base = ₹1200
# Discount = 15% of ₹1200 = ₹180
# Final = ₹1020
# ============================================================

def test_membership_discount():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="10:00",
        duration_minutes=60,
        is_member=True
    )

    assert result["is_member"] is True
    assert result["discount_rate"] == 0.15
    assert result["discount"] == 180.0
    assert result["surcharge"] == 0.0
    assert result["final_price"] == 1020.0


# ============================================================
# 11. Peak + Membership
#
# Base = ₹1200
# Peak surcharge = ₹120
# Subtotal = ₹1320
#
# Membership discount:
# 15% of ₹1320 = ₹198
#
# Final = ₹1122
# ============================================================

def test_peak_and_membership_discount():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="19:00",
        duration_minutes=60,
        is_member=True
    )

    assert result["base_price"] == 1200.0
    assert result["surcharge"] == 120.0
    assert result["discount"] == 198.0
    assert result["final_price"] == 1122.0


# ============================================================
# 12. Multiple-hour football booking
#
# 2 hours outside peak:
#
# ₹1200 × 2 = ₹2400
# ============================================================

def test_multiple_hour_booking():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-10",
        start_time="10:00",
        duration_minutes=120,
        is_member=False
    )

    assert result["duration_hours"] == 2.0
    assert result["base_price"] == 2400.0
    assert result["surcharge"] == 0.0
    assert result["final_price"] == 2400.0


# ============================================================
# 13. Invalid resource
# ============================================================

def test_invalid_resource():
    with pytest.raises(ValueError):
        calculate_price(
            resource_id="INVALID",
            booking_date="2026-09-10",
            start_time="10:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 14. Invalid date
# ============================================================

def test_invalid_date():
    with pytest.raises(ValueError):
        calculate_price(
            resource_id="FT1",
            booking_date="10-09-2026",
            start_time="10:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 15. Invalid start time
# ============================================================

def test_invalid_start_time():
    with pytest.raises(ValueError):
        calculate_price(
            resource_id="FT1",
            booking_date="2026-09-10",
            start_time="25:00",
            duration_minutes=60,
            is_member=False
        )


# ============================================================
# 16. Invalid duration
# ============================================================

def test_invalid_duration():
    with pytest.raises(ValueError):
        calculate_price(
            resource_id="FT1",
            booking_date="2026-09-10",
            start_time="10:00",
            duration_minutes="60",
            is_member=False
        )


# ============================================================
# 17. Negative duration
# ============================================================

def test_negative_duration():
    with pytest.raises(ValueError):
        calculate_price(
            resource_id="FT1",
            booking_date="2026-09-10",
            start_time="10:00",
            duration_minutes=-60,
            is_member=False
        )


# ============================================================
# 18. Invalid membership value
# ============================================================

def test_invalid_membership_value():
    with pytest.raises(ValueError):
        calculate_price(
            resource_id="FT1",
            booking_date="2026-09-10",
            start_time="10:00",
            duration_minutes=60,
            is_member="yes"
        )