from datetime import datetime

import pytest

from backend.tools.availability import check_availability
from backend.tools.booking import book_slot
from backend.tools.cancellation import cancel_booking


HOLIDAY = "2026-10-02"


def test_u1_holiday_policy_is_present_in_knowledge_base():
    text = open(
        "data/knowledge_base/opening_hours.txt",
        encoding="utf-8"
    ).read()

    assert "closed on major national holidays" in text


def test_u2_availability_rejects_configured_holiday(monkeypatch):
    monkeypatch.setenv("HOLIDAY_DATES", HOLIDAY)

    with pytest.raises(ValueError, match="closed"):
        check_availability(
            booking_date=HOLIDAY,
            start_time="10:00",
            duration_minutes=60,
            resource_id="BC1"
        )


def test_u3_booking_rejects_configured_holiday(monkeypatch):
    monkeypatch.setenv("HOLIDAY_DATES", HOLIDAY)

    with pytest.raises(ValueError, match="closed"):
        book_slot(
            customer_phone="9876543210",
            resource_id="BC1",
            booking_date=HOLIDAY,
            start_time="10:00",
            duration_minutes=60,
            is_member=True
        )
