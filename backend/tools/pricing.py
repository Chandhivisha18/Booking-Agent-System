from datetime import datetime,date,time
from decimal import Decimal, ROUND_HALF_UP

from backend.database.repositories.resource_repository import (
    ResourceRepository
)

from backend.tools.policies import (
    minimum_duration_for_resource
)


# ============================================================
# Pricing Rules from Knowledge Base
# ============================================================

PEAK_SURCHARGE_RATE = Decimal("0.10")
MEMBERSHIP_DISCOUNT_RATE = Decimal("0.15")


# ============================================================
# Validation Helpers
# ============================================================

def _validate_date(booking_date):

    if isinstance(booking_date, date):
        return booking_date

    try:
        return datetime.strptime(
            booking_date,
            "%Y-%m-%d"
        ).date()

    except (ValueError, TypeError):
        raise ValueError(
            "Invalid date. Use YYYY-MM-DD format."
        )
    try:
        return datetime.strptime(
            booking_date,
            "%Y-%m-%d"
        ).date()

    except (ValueError, TypeError):
        raise ValueError(
            "Invalid date. Use YYYY-MM-DD format."
        )


def _validate_start_time(start_time):

    if isinstance(start_time, time):
        return start_time

    try:

        return datetime.strptime(
            str(start_time),
            "%H:%M"
        ).time()

    except (ValueError, TypeError):

        raise ValueError(
            "Invalid start time. Use HH:MM format."
        )
    try:
        return datetime.strptime(
            start_time,
            "%H:%M"
        ).time()

    except (ValueError, TypeError):
        raise ValueError(
            "Invalid start time. Use HH:MM format."
        )


def _validate_duration(duration_minutes):
    if not isinstance(duration_minutes, int):
        raise ValueError(
            "Duration must be an integer number of minutes."
        )

    if duration_minutes <= 0:
        raise ValueError(
            "Duration must be greater than 0."
        )

    return duration_minutes


def _validate_member_status(is_member):
    if not isinstance(is_member, bool):
        raise ValueError(
            "is_member must be True or False."
        )

    return is_member


# ============================================================
# Peak Hour Rule
# ============================================================

def _is_peak_period(booking_date, start_time):
    """
    Peak hours:

    Weekdays:
        18:00 - 21:00

    Weekends:
        Entire day
    """

    # Monday = 0
    # Tuesday = 1
    # Wednesday = 2
    # Thursday = 3
    # Friday = 4
    # Saturday = 5
    # Sunday = 6

    weekday = booking_date.weekday()

    # Weekend
    if weekday >= 5:
        return True

    # Weekday peak: 18:00 - 21:00
    peak_start = datetime.strptime(
        "18:00",
        "%H:%M"
    ).time()

    peak_end = datetime.strptime(
        "21:00",
        "%H:%M"
    ).time()

    return peak_start <= start_time < peak_end


# ============================================================
# Calculate Price
# ============================================================

def calculate_price(
    resource_id,
    booking_date,
    start_time,
    duration_minutes,
    is_member=False
):
    """
    Calculate the booking price.

    Workflow:

    Resource
        ↓
    Get Hourly Rate
        ↓
    Calculate Duration
        ↓
    Base Price
        ↓
    Check Peak / Weekend Rule
        ↓
    Apply 10% Surcharge
        ↓
    Check Membership
        ↓
    Apply 15% Discount
        ↓
    Final Price
    """

    # --------------------------------------------------------
    # Validate inputs
    # --------------------------------------------------------

    parsed_date = _validate_date(booking_date)

    parsed_start_time = _validate_start_time(
        start_time
    )

    duration_minutes = _validate_duration(
        duration_minutes
    )

    is_member = _validate_member_status(
        is_member
    )

    # --------------------------------------------------------
    # Get resource
    # --------------------------------------------------------

    resource = ResourceRepository.get_resource_by_id(
        resource_id
    )

    if resource is None:
        raise ValueError(
            f"Resource not found: {resource_id}"
        )

    minimum_duration = minimum_duration_for_resource(
        resource
    )

    if duration_minutes < minimum_duration:
        raise ValueError(
            f"{resource.name} requires a minimum booking "
            f"duration of {minimum_duration} minutes."
        )

    # --------------------------------------------------------
    # Calculate duration in hours
    # --------------------------------------------------------

    duration_hours = (
        Decimal(duration_minutes) / Decimal("60")
    )

    # --------------------------------------------------------
    # Get hourly rate
    # --------------------------------------------------------

    hourly_rate = Decimal(
        str(resource.hourly_rate)
    )

    # --------------------------------------------------------
    # Base price
    # --------------------------------------------------------

    base_price = hourly_rate * duration_hours

    # --------------------------------------------------------
    # Peak / Weekend surcharge
    # --------------------------------------------------------

    surcharge = Decimal("0.00")

    peak_period = _is_peak_period(
        parsed_date,
        parsed_start_time
    )

    if peak_period:
        surcharge = (
            base_price * PEAK_SURCHARGE_RATE
        )

    # --------------------------------------------------------
    # Price after surcharge
    # --------------------------------------------------------

    price_after_surcharge = (
        base_price + surcharge
    )

    # --------------------------------------------------------
    # Membership discount
    # --------------------------------------------------------

    discount = Decimal("0.00")

    if is_member:
        discount = (
            price_after_surcharge
            * MEMBERSHIP_DISCOUNT_RATE
        )

    # --------------------------------------------------------
    # Final price
    # --------------------------------------------------------

    final_price = (
        price_after_surcharge - discount
    )

    # --------------------------------------------------------
    # Round to 2 decimal places
    # --------------------------------------------------------

    base_price = base_price.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    surcharge = surcharge.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    discount = discount.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    final_price = final_price.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    # --------------------------------------------------------
    # Return detailed result
    # --------------------------------------------------------

    return {
        "resource_id": resource.resource_id,
        "resource_name": resource.name,
        "booking_date": str(parsed_date),
        "start_time": start_time,
        "duration_minutes": duration_minutes,
        "duration_hours": float(duration_hours),
        "hourly_rate": float(hourly_rate),
        "base_price": float(base_price),
        "peak_period": peak_period,
        "surcharge_rate": float(PEAK_SURCHARGE_RATE),
        "surcharge": float(surcharge),
        "is_member": is_member,
        "discount_rate": float(MEMBERSHIP_DISCOUNT_RATE),
        "discount": float(discount),
        "final_price": float(final_price)
    }