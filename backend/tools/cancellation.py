from datetime import datetime, timedelta

from backend.database.repositories.booking_repository import (
    BookingRepository
)

from backend.tools.waitlist import (
    get_next_waitlisted_customer,
    allocate_waitlist_slot
)


# ============================================================
# Cancellation Policy
# ============================================================

CANCELLATION_NOTICE_HOURS = 2


# ============================================================
# Helper — Get Current Date/Time
# ============================================================

def _get_current_datetime():
    """
    Return the current local date and time.

    This is kept in a separate function so that tests can
    provide a fixed datetime when required.
    """

    return datetime.now()


# ============================================================
# Main Cancellation Function
# ============================================================

def cancel_booking(
    booking_id,
    current_datetime=None
):
    """
    Cancel an existing booking.

    If cancellation is successful, the function also checks
    whether a customer is waiting for the released slot.

    The waitlisted customer is only identified at this stage.
    The booking is not automatically created for that customer.
    """

    # ========================================================
    # STEP 1 — Validate Booking ID
    # ========================================================

    if booking_id is None:
        raise ValueError(
            "Booking ID is required."
        )

    booking_id = str(booking_id).strip()

    if not booking_id:
        raise ValueError(
            "Booking ID is required."
        )

    # ========================================================
    # STEP 2 — Find Booking
    # ========================================================

    booking = BookingRepository.get_booking_by_id(
        booking_id
    )

    # ========================================================
    # STEP 3 — Booking Not Found
    # ========================================================

    if booking is None:
        return {
            "success": False,
            "status": "not found",
            "booking_id": booking_id,
            "message": (
                f"Booking not found: {booking_id}"
            )
        }

    # ========================================================
    # STEP 4 — Check Already Cancelled
    # ========================================================

    if (
        booking.status is not None
        and booking.status.lower() == "cancelled"
    ):
        return {
            "success": False,
            "status": "cancelled",
            "booking_id": booking.booking_id,
            "message": (
                f"Booking {booking.booking_id} "
                f"is already cancelled."
            )
        }

    # ========================================================
    # STEP 5 — Get Current Date/Time
    # ========================================================

    if current_datetime is None:
        current_datetime = _get_current_datetime()

    # ========================================================
    # STEP 6 — Combine Booking Date + Start Time
    # ========================================================

    booking_datetime = datetime.combine(
        booking.booking_date,
        booking.start_time
    )

    # ========================================================
    # STEP 7 — Calculate Time Until Booking
    # ========================================================

    time_until_booking = (
        booking_datetime - current_datetime
    )

    # ========================================================
    # STEP 8 — Cancellation Policy
    # ========================================================

    cancellation_deadline = (
        booking_datetime
        - timedelta(
            hours=CANCELLATION_NOTICE_HOURS
        )
    )

    cancellation_allowed = (
           current_datetime <= cancellation_deadline
    )

    # ========================================================
    # STEP 9 — Cancellation Too Late
    # ========================================================

    if not cancellation_allowed:
        return {
            "success": False,
            "status": booking.status,
            "booking_id": booking.booking_id,
            "message": (
                "Cancellation is not allowed. "
                "Bookings can only be cancelled "
                "more than 2 hours before the "
                "scheduled start time."
            ),
            "booking_date": str(
                booking.booking_date
            ),
            "start_time": booking.start_time.strftime(
                "%H:%M"
            ),
            "hours_until_booking": round(
                time_until_booking.total_seconds()
                / 3600,
                2
            ),
            "cancellation_allowed": False
        }

    # ========================================================
    # STEP 10 — Update Booking Status
    # ========================================================

    updated_booking = (
        BookingRepository.update_booking_status(
            booking.booking_id,
            "cancelled"
        )
    )

    # ========================================================
    # STEP 11 — Find Next Waitlisted Customer
    # ========================================================

    next_waitlisted_customer = (
        get_next_waitlisted_customer(
            resource_id=(
                updated_booking.resource.resource_id
            ),
            booking_date=(
                updated_booking.booking_date
            ),
            start_time=(
                updated_booking.start_time
            )
        )
    )

    # ========================================================
    # STEP 12 — Prepare Waitlist Information
    # ========================================================

    waitlist_information = None

    if next_waitlisted_customer is not None:
        allocation = allocate_waitlist_slot(
            resource_id=updated_booking.resource.resource_id,
            booking_date=updated_booking.booking_date,
            start_time=updated_booking.start_time
        )
        waitlist_information = {
            "waitlist_id": (
                next_waitlisted_customer.waitlist_id
            ),
            "customer_id": (
                next_waitlisted_customer.customer.customer_id
            ),
            "customer_name": (
                next_waitlisted_customer.customer.name
            ),
            "is_member": (
                next_waitlisted_customer.is_member
            ),
            "status": (
                allocation["status"]
            )
        }

    # ========================================================
    # STEP 13 — Prepare Cancellation Result
    # ========================================================

    result = {
        "success": True,
        "status": "cancelled",
        "booking_id": updated_booking.booking_id,
        "customer_id": (
            updated_booking.customer.customer_id
        ),
        "customer_name": (
            updated_booking.customer.name
        ),
        "resource_id": (
            updated_booking.resource.resource_id
        ),
        "resource_name": (
            updated_booking.resource.name
        ),
        "booking_date": str(
            updated_booking.booking_date
        ),
        "start_time": (
            updated_booking.start_time.strftime(
                "%H:%M"
            )
        ),
        "end_time": (
            updated_booking.end_time.strftime(
                "%H:%M"
            )
        ),
        "total_price": float(
            updated_booking.total_price
        ),
        "hours_until_booking": round(
            time_until_booking.total_seconds()
            / 3600,
            2
        ),
        "cancellation_allowed": True,
        "waitlist_customer": waitlist_information,
        "message": (
            f"Booking {updated_booking.booking_id} "
            "has been cancelled successfully."
        )
    }

    # ========================================================
    # STEP 14 — Add Waitlist Message
    # ========================================================

    if next_waitlisted_customer is not None:
        result["message"] += (
            " A waitlisted customer is eligible "
            "for this released slot."
        )

    return result