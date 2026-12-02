from datetime import datetime, timedelta, date
from decimal import Decimal
from uuid import uuid4

from backend.database.repositories.customer_repository import (
    CustomerRepository
)

from backend.database.repositories.resource_repository import (
    ResourceRepository
)

from backend.database.repositories.booking_repository import (
    BookingRepository
)

from backend.database.models import Booking

from backend.tools.availability import check_availability

from backend.tools.pricing import calculate_price

from backend.tools.policies import (
    is_facility_holiday,
    minimum_duration_for_resource
)


# ============================================================
# Validation Helpers
# ============================================================

def _validate_date(booking_date):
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


def _validate_phone(phone):
    if phone is None:
        raise ValueError(
            "Customer phone number is required."
        )

    phone = str(phone).strip()

    if not phone:
        raise ValueError(
            "Customer phone number is required."
        )

    return phone


def _validate_advance_booking_window(
    booking_date,
    is_member=False
):
    """
    Validate how far in advance a customer can book.

    Rules:

    Non-member:
        Can book up to 3 days ahead.

    Member:
        Can book up to 7 days ahead.

    The booking date is compared with the current system date.
    """

    today = date.today()

    maximum_days_ahead = 7 if is_member else 3

    latest_allowed_date = (
        today + timedelta(days=maximum_days_ahead)
    )

    if booking_date < today:
        raise ValueError(
            "Bookings cannot be made for a past date."
        )

    if booking_date > latest_allowed_date:
        customer_type = (
            "Members"
            if is_member
            else "Non-members"
        )

        raise ValueError(
            f"{customer_type} can book only "
            f"{maximum_days_ahead} days ahead. "
            f"The latest allowed booking date is "
            f"{latest_allowed_date.strftime('%Y-%m-%d')}."
        )


# ============================================================
# Generate Booking ID
# ============================================================

def _generate_booking_id():
    """
    Generate a unique booking ID.

    Example:
        BKG-A1B2C3D4
    """

    return "BKG-" + uuid4().hex[:8].upper()


# ============================================================
# Book Slot
# ============================================================

def book_slot(
    customer_phone,
    resource_id,
    booking_date,
    start_time,
    duration_minutes,
    is_member=False
):
    """
    Create a new turf booking.

    Workflow:

    Booking Request
          ↓
    Validate Customer
          ↓
    Validate Resource
          ↓
    Validate Date and Time
          ↓
    Validate Advance-Booking Window
          ↓
    Check Availability Again
          ↓
    Calculate Price
          ↓
    Begin Database Transaction
          ↓
    Create Booking
          ↓
    Commit Transaction
          ↓
    Return Booking Confirmation
    """

    # ========================================================
    # STEP 1 — Validate Customer Input
    # ========================================================

    customer_phone = _validate_phone(
        customer_phone
    )

    # ========================================================
    # STEP 2 — Validate Resource Input
    # ========================================================

    if not resource_id:
        raise ValueError(
            "Resource ID is required."
        )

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

    if minimum_duration and duration_minutes < minimum_duration:
        raise ValueError(
            f"{resource.name} requires a minimum booking "
            f"duration of {minimum_duration} minutes."
        )

    # ========================================================
    # STEP 3 — Validate Date
    # ========================================================

    parsed_date = _validate_date(
        booking_date
    )

    if is_facility_holiday(parsed_date):
        raise ValueError(
            f"The facility is closed on {parsed_date}."
        )

    # ========================================================
    # STEP 4 — Validate Advance-Booking Window
    #
    # Non-member: maximum 3 days ahead
    # Member: maximum 7 days ahead
    #
    # This validation happens before availability checking,
    # pricing, and database insertion.
    # ========================================================

    _validate_advance_booking_window(
        booking_date=parsed_date,
        is_member=is_member
    )

    # ========================================================
    # STEP 5 — Validate Start Time
    # ========================================================

    parsed_start_time = _validate_start_time(
        start_time
    )

    # ========================================================
    # STEP 6 — Validate Duration
    # ========================================================

    duration_minutes = _validate_duration(
        duration_minutes
    )

    # ========================================================
    # STEP 7 — Validate End Time
    # ========================================================

    start_datetime = datetime.combine(
        parsed_date,
        parsed_start_time
    )

    end_datetime = (
        start_datetime
        + timedelta(minutes=duration_minutes)
    )

    if end_datetime.date() != parsed_date:
        raise ValueError(
            "Booking cannot extend into the next day."
        )

    parsed_end_time = end_datetime.time()

    # ========================================================
    # STEP 8 — Validate Opening Hours
    #
    # We use availability.py as the source of truth.
    # ========================================================

    # Opening-hours validation is performed by
    # check_availability() in the next validation step.

    # ========================================================
    # STEP 9 — Validate Customer
    # ========================================================

    customer = CustomerRepository.get_customer_by_phone(
        customer_phone
    )

    if customer is None:
        raise ValueError(
            f"Customer not found with phone: "
            f"{customer_phone}"
        )

    # ========================================================
    # STEP 10 — Check Availability Again
    #
    # THIS IS CRITICAL.
    #
    # We do NOT trust a previous availability result.
    # ========================================================

    available_resources = check_availability(
        booking_date=booking_date,
        start_time=start_time,
        duration_minutes=duration_minutes,
        resource_id=resource_id
    )

    if not available_resources:
        raise ValueError(
            f"Resource {resource_id} is not available "
            f"for {booking_date} at {start_time} "
            f"for {duration_minutes} minutes."
        )

    # ========================================================
    # STEP 11 — Calculate Price
    # ========================================================

    price_details = calculate_price(
        resource_id=resource_id,
        booking_date=booking_date,
        start_time=start_time,
        duration_minutes=duration_minutes,
        is_member=is_member
    )

    total_price = Decimal(
        str(price_details["final_price"])
    )

    # ========================================================
    # STEP 12 — Generate Booking ID
    # ========================================================

    booking_id = _generate_booking_id()

    # ========================================================
    # STEP 13 — Database Transaction
    #
    # The booking creation is performed inside a transaction.
    # If creation fails, the transaction is rolled back.
    # ========================================================

    database = Booking._meta.database

    with database.atomic():

        booking = BookingRepository.create_booking(
            booking_id=booking_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=parsed_date,
            start_time=parsed_start_time,
            end_time=parsed_end_time,
            status="confirmed",
            total_price=total_price
        )

    # ========================================================
    # STEP 14 — Return Booking Confirmation
    # ========================================================

    return {
        "success": True,

        "booking_id": booking.booking_id,

        "status": booking.status,

        "customer_id": customer.customer_id,

        "customer_name": customer.name,

        "resource_id": resource.resource_id,

        "resource_name": resource.name,

        "booking_date": str(
            booking.booking_date
        ),

        "start_time": booking.start_time.strftime(
            "%H:%M"
        ),

        "end_time": booking.end_time.strftime(
            "%H:%M"
        ),

        "duration_minutes": duration_minutes,

        "total_price": float(
            booking.total_price
        )
    }