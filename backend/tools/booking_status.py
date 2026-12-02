from backend.database.repositories.booking_repository import (
    BookingRepository
)


def get_booking_status(booking_id):
    """
    Get the status and details of a booking.

    Workflow:

    Booking ID
          ↓
    Find Booking
          ↓
    Does Booking Exist?
       /          \
     YES           NO
      ↓             ↓
    Return       Return
    Details     Not Found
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
    # STEP 3 — Booking Does Not Exist
    # ========================================================

    if booking is None:
        return {
            "success": False,
            "status": "not found",
            "booking_id": booking_id,
            "message": f"Booking not found: {booking_id}"
        }

    # ========================================================
    # STEP 4 — Get Booking Status
    # ========================================================

    status = booking.status

    if status is not None:
        status = status.lower()

    # ========================================================
    # STEP 5 — Return Booking Details
    # ========================================================

    return {
        "success": True,
        "booking_id": booking.booking_id,
        "status": status,
        "customer_id": booking.customer.customer_id,
        "customer_name": booking.customer.name,
        "customer_phone": booking.customer.phone,
        "resource_id": booking.resource.resource_id,
        "resource_name": booking.resource.name,
        "resource_type": booking.resource.type,
        "booking_date": str(booking.booking_date),
        "start_time": booking.start_time.strftime("%H:%M"),
        "end_time": booking.end_time.strftime("%H:%M"),
        "total_price": float(booking.total_price)
    }