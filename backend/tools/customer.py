import re
from datetime import datetime

from backend.database.repositories.customer_repository import CustomerRepository
from backend.database.repositories.booking_repository import BookingRepository


# ============================================================
# Normalize Phone Number
# ============================================================

def normalize_phone_number(phone):
    """Normalize a phone number to a 10-digit national format."""

    if phone is None:
        raise ValueError("Phone number is required.")

    value = str(phone).strip()

    if not value:
        raise ValueError("Phone number is required.")

    digits = re.sub(r"\D+", "", value)

    if len(digits) == 10:
        return digits

    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]

    raise ValueError(
        "Invalid phone number. Phone must contain exactly 10 digits."
    )


# ============================================================
# Normalize Customer Name
# ============================================================

def normalize_customer_name(name):
    """Collapse repeated spaces and trim leading/trailing whitespace."""

    if name is None:
        return ""

    return " ".join(str(name).strip().split())


# ============================================================
# Validate Phone Number
# ============================================================

def validate_phone(phone):
    """Validate and normalize customer phone numbers."""

    return normalize_phone_number(phone)


# ============================================================
# Get Customer
# ============================================================

def get_customer(phone):
    """
    Find a customer using their phone number.

    Flow:

        Phone Number
              ↓
        Validate Format
              ↓
        Search Customer
              ↓
        Customer Found?
              ↓
        Return Customer Information
    """

    phone = validate_phone(phone)

    customer = CustomerRepository.get_customer_by_phone(phone)

    if customer is None:
        return {
            "success": False,
            "status": "not found",
            "phone": phone,
            "message": "Customer not found."
        }

    return {
        "success": True,
        "status": "found",
        "customer_id": customer.customer_id,
        "name": customer.name,
        "phone": customer.phone,
        "message": "Customer found successfully."
    }


# ============================================================
# Get Customer Bookings
# ============================================================

def get_customer_bookings(phone):
    """
    Return booking history for a customer.

    Flow:

        Customer
            ↓
        Get Customer ID
            ↓
        Query Bookings
            ↓
        Sort by Date
            ↓
        Return History
    """

    phone = validate_phone(phone)

    customer = CustomerRepository.get_customer_by_phone(phone)

    if customer is None:
        return {
            "success": False,
            "status": "not found",
            "phone": phone,
            "bookings": [],
            "message": "Customer not found."
        }

    bookings = BookingRepository.get_customer_bookings(
        customer.customer_id
    )

    # Sort bookings by booking date and start time
    bookings = sorted(
        bookings,
        key=lambda booking: (
            booking.booking_date,
            booking.start_time
        )
    )

    booking_history = []

    for booking in bookings:

        booking_history.append({
    "booking_id": booking.booking_id,
    "resource_id": booking.resource_id,
    "booking_date": booking.booking_date.strftime("%Y-%m-%d"),
    "start_time": booking.start_time.strftime("%H:%M"),
    "end_time": booking.end_time.strftime("%H:%M"),
    "duration_minutes": int(
        (
            datetime.combine(
                booking.booking_date,
                booking.end_time
            )
            -
            datetime.combine(
                booking.booking_date,
                booking.start_time
            )
        ).total_seconds() / 60
    ),
    "total_price": float(booking.total_price),
    "status": booking.status
})
    return {
        "success": True,
        "status": "found",
        "customer_id": customer.customer_id,
        "customer_name": customer.name,
        "phone": customer.phone,
        "bookings": booking_history,
        "message": "Booking history retrieved successfully."
    }