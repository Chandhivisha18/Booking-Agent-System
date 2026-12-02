import os
from datetime import date


MINIMUM_DURATION_BY_RESOURCE_TYPE = {
    "football": 60,
    "indoor": 120
}


def minimum_duration_for_resource(resource):
    return MINIMUM_DURATION_BY_RESOURCE_TYPE.get(
        resource.type.lower(),
        0
    )


def configured_holidays():
    values = os.getenv("HOLIDAY_DATES", "")
    holidays = set()

    for value in values.split(","):
        value = value.strip()

        if not value:
            continue

        try:
            holidays.add(date.fromisoformat(value))
        except ValueError:
            raise ValueError(
                "HOLIDAY_DATES must contain YYYY-MM-DD values."
            )

    return holidays


def is_facility_holiday(booking_date):
    return booking_date in configured_holidays()
