from datetime import date

import pytest

from backend.agent.tools import booking_tool
from backend.tools.booking import book_slot


class FrozenDate(date):
    @classmethod
    def today(cls):
        return cls(2026, 9, 15)


def test_non_member_exactly_three_days_ahead_is_allowed(monkeypatch):
    monkeypatch.setattr("backend.tools.booking.date", FrozenDate)

    result = book_slot(
        customer_phone="9988776655",
        resource_id="BC2",
        booking_date="2026-09-18",
        start_time="10:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["success"] is True
    from backend.database.models import Booking
    Booking.delete_by_id(result["booking_id"])


def test_non_member_four_days_ahead_is_rejected(monkeypatch):
    monkeypatch.setattr("backend.tools.booking.date", FrozenDate)

    with pytest.raises(ValueError, match="3 days ahead"):
        book_slot(
            customer_phone="9988776655",
            resource_id="BC2",
            booking_date="2026-09-19",
            start_time="10:00",
            duration_minutes=60,
            is_member=False
        )


def test_verified_member_exactly_seven_days_ahead_is_allowed(monkeypatch):
    monkeypatch.setattr("backend.tools.booking.date", FrozenDate)

    result = booking_tool({
        "customer_phone": "9876543210",
        "customer_name": "Arjun Mehta",
        "resource_id": "BC2",
        "booking_date": "2026-09-22",
        "start_time": "15:00",
        "duration_minutes": 60,
        "is_member": True
    })

    assert result["success"] is True
    from backend.database.models import Booking
    Booking.delete_by_id(result["booking_id"])


def test_verified_member_eight_days_ahead_is_rejected(monkeypatch):
    monkeypatch.setattr("backend.tools.booking.date", FrozenDate)

    with pytest.raises(ValueError, match="7 days ahead"):
        book_slot(
            customer_phone="9876543210",
            resource_id="BC2",
            booking_date="2026-09-23",
            start_time="15:00",
            duration_minutes=60,
            is_member=True
        )