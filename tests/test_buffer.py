from datetime import date, time
from uuid import uuid4

import pytest

from backend.database.models import Booking, Customer, Resource
from backend.tools.availability import check_availability


@pytest.fixture
def seeded_booking():
    customer = Customer.get(Customer.phone == "9988776655")
    resource = Resource.get(Resource.resource_id == "BC1")
    booking_id = f"T-BUFFER-{uuid4().hex[:8]}"

    booking = Booking.create(
        booking_id=booking_id,
        customer=customer,
        resource=resource,
        booking_date=date(2026, 10, 5),
        start_time=time(10, 0),
        end_time=time(11, 0),
        status="confirmed",
        total_price=300
    )

    try:
        yield booking
    finally:
        Booking.delete().where(
            Booking.booking_id == booking_id
        ).execute()


def test_t1_buffer_rejects_immediate_start(seeded_booking):
    assert check_availability(
        booking_date="2026-10-05",
        start_time="11:00",
        duration_minutes=60,
        resource_id="BC1"
    ) == []


def test_t2_buffer_rejects_five_minute_start(seeded_booking):
    assert check_availability(
        booking_date="2026-10-05",
        start_time="11:05",
        duration_minutes=60,
        resource_id="BC1"
    ) == []


def test_t3_buffer_allows_ten_minute_start(seeded_booking):
    available = check_availability(
        booking_date="2026-10-05",
        start_time="11:10",
        duration_minutes=60,
        resource_id="BC1"
    )

    assert len(available) == 1
    assert available[0]["resource_id"] == "BC1"


def test_t2_buffer_rejects_nine_minute_start(seeded_booking):
    assert check_availability(
        booking_date="2026-10-05",
        start_time="11:09",
        duration_minutes=60,
        resource_id="BC1"
    ) == []


def test_t3_buffer_allows_eleven_minute_start(seeded_booking):
    available = check_availability(
        booking_date="2026-10-05",
        start_time="11:11",
        duration_minutes=60,
        resource_id="BC1"
    )

    assert len(available) == 1
    assert available[0]["resource_id"] == "BC1"


def test_overlapping_booking_is_rejected(seeded_booking):
    assert check_availability(
        booking_date="2026-10-05",
        start_time="10:30",
        duration_minutes=60,
        resource_id="BC1"
    ) == []


def test_cancelled_booking_does_not_block_availability():
    customer = Customer.get(Customer.phone == "9988776655")
    resource = Resource.get(Resource.resource_id == "BC1")
    booking_id = f"T-BUFFER-CANCELLED-{uuid4().hex[:8]}"

    Booking.create(
        booking_id=booking_id,
        customer=customer,
        resource=resource,
        booking_date=date(2026, 10, 6),
        start_time=time(10, 0),
        end_time=time(11, 0),
        status="cancelled",
        total_price=300
    )

    try:
        available = check_availability(
            booking_date="2026-10-06",
            start_time="11:00",
            duration_minutes=60,
            resource_id="BC1"
        )
        assert len(available) == 1
    finally:
        Booking.delete().where(Booking.booking_id == booking_id).execute()


def test_different_resource_does_not_block_availability(seeded_booking):
    available = check_availability(
        booking_date="2026-10-05",
        start_time="10:00",
        duration_minutes=60,
        resource_id="BC2"
    )

    assert len(available) == 1
    assert available[0]["resource_id"] == "BC2"


def test_t4_allowed_booking_record_shape(seeded_booking):
    booking = Booking.create(
        booking_id=f"T-BUFFER-CHILD-{uuid4().hex[:8]}",
        customer=seeded_booking.customer,
        resource=seeded_booking.resource,
        booking_date=date(2026, 10, 5),
        start_time=time(11, 10),
        end_time=time(12, 10),
        status="confirmed",
        total_price=300
    )

    try:
        saved = Booking.get_by_id(booking.booking_id)
        assert saved.resource.resource_id == "BC1"
        assert saved.booking_date == date(2026, 10, 5)
        assert saved.start_time == time(11, 10)
        assert saved.end_time == time(12, 10)
        assert saved.status == "confirmed"
    finally:
        Booking.delete().where(
            Booking.booking_id == booking.booking_id
        ).execute()
