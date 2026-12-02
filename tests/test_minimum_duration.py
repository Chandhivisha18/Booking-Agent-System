import pytest

from backend.tools.availability import check_availability
from backend.tools.pricing import calculate_price


@pytest.mark.parametrize(
    "resource_id,duration",
    [("FT1", 59), ("MR1", 119)]
)
def test_resource_minimum_duration_is_enforced(resource_id, duration):
    with pytest.raises(ValueError, match="minimum booking duration"):
        check_availability(
            booking_date="2026-09-17",
            start_time="10:00",
            duration_minutes=duration,
            resource_id=resource_id
        )


def test_football_minimum_duration_is_accepted():
    result = calculate_price(
        resource_id="FT1",
        booking_date="2026-09-17",
        start_time="10:00",
        duration_minutes=60,
        is_member=False
    )
    assert result["duration_minutes"] == 60


def test_multipurpose_room_minimum_duration_is_accepted():
    result = calculate_price(
        resource_id="MR1",
        booking_date="2026-09-17",
        start_time="10:00",
        duration_minutes=120,
        is_member=False
    )
    assert result["duration_minutes"] == 120
