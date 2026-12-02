from datetime import date, time

from backend.tools.waitlist import (
    get_next_waitlisted_customer
)
from backend.database.models import PeakHourWaitlist


def test_next_waitlisted_customer_is_member_first():
    entry = get_next_waitlisted_customer(
        resource_id="BC1",
        booking_date=date(2026, 10, 10),
        start_time=time(19, 0)
    )

    assert entry is not None
    assert entry.is_member is True
    assert entry.status == "waiting"