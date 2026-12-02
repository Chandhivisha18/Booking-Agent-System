from datetime import date, timedelta

import pytest

from backend.database.models import Booking
from backend.tools.availability import check_availability
from backend.tools.booking import book_slot


@pytest.fixture
def isolated_booking():
    """Create and clean up only a booking owned by the current test."""

    created_booking_ids = []
    candidate_dates = [
        date.today() + timedelta(days=3),
        date.today() + timedelta(days=2),
        date.today() + timedelta(days=1),
    ]
    candidate_resources = ("MR1", "BC2", "BC1")
    candidate_start_times = ("15:00", "14:00", "16:00", "17:00")

    def create(target_times=()):
        for booking_date in candidate_dates:
            for resource_id in candidate_resources:
                for start_time in candidate_start_times:
                    try:
                        original_available = check_availability(
                            booking_date=str(booking_date),
                            start_time=start_time,
                            duration_minutes=60,
                            resource_id=resource_id
                        )
                    except ValueError:
                        continue
                    if not original_available:
                        continue

                    target_available = True
                    for target_time in target_times:
                        try:
                            target_available = target_available and bool(
                                check_availability(
                                    booking_date=str(booking_date),
                                    start_time=target_time,
                                    duration_minutes=60,
                                    resource_id=resource_id
                                )
                            )
                        except ValueError:
                            target_available = False
                    if not target_available:
                        continue

                    result = book_slot(
                        customer_phone="9876543210",
                        resource_id=resource_id,
                        booking_date=str(booking_date),
                        start_time=start_time,
                        duration_minutes=60,
                        is_member=False
                    )
                    booking_id = result["booking_id"]
                    created_booking_ids.append(booking_id)
                    return result

        raise AssertionError("No isolated booking slot was available for the test.")

    yield create

    Booking.delete().where(
        Booking.booking_id.in_(created_booking_ids)
    ).execute()
