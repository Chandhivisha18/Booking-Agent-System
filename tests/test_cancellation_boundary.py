from datetime import datetime, timedelta

from backend.database.models import Booking
from backend.tools.cancellation import cancel_booking


def test_cancellation_is_allowed_exactly_two_hours_before(monkeypatch):
    booking = Booking.get_by_id("BKG1001")
    original_status = booking.status
    original_date = booking.booking_date
    original_start = booking.start_time

    monkeypatch.setattr(
        "backend.tools.cancellation.BookingRepository.get_booking_by_id",
        lambda booking_id: booking
    )

    try:
        booking_start = datetime.combine(
            original_date,
            original_start
        )

        result = cancel_booking(
            booking.booking_id,
            current_datetime=booking_start - timedelta(hours=2)
        )
        assert result["cancellation_allowed"] is True
    finally:
        booking.status = original_status
        booking.save()
