from datetime import datetime, date, time, timedelta

from backend.database.repositories.booking_repository import (
    BookingRepository
)

from backend.tools.availability import (
    check_availability
)

from backend.tools.pricing import (
    calculate_price
)


# ==========================================
# Validation Helpers
# ==========================================

def _validate_booking_id(booking_id):

    if booking_id is None:

        raise ValueError(
            "Booking ID is required."
        )

    if not isinstance(
        booking_id,
        str
    ):

        raise ValueError(
            "Booking ID must be a string."
        )

    booking_id = booking_id.strip()

    if not booking_id:

        raise ValueError(
            "Booking ID is required."
        )

    return booking_id


def _validate_date(value):

    if value is None:

        raise ValueError(
            "Booking date is required."
        )

    # datetime object
    if isinstance(
        value,
        datetime
    ):

        return value.date()

    # date object
    if isinstance(
        value,
        date
    ):

        return value

    try:

        return datetime.strptime(
            str(value),
            "%Y-%m-%d"
        ).date()

    except (
        ValueError,
        TypeError
    ):

        raise ValueError(
            "Date must be in YYYY-MM-DD format."
        )


def _validate_start_time(value):

    if value is None:

        raise ValueError(
            "Start time is required."
        )

    # datetime.time object
    if isinstance(
        value,
        time
    ):

        return value

    try:

        return datetime.strptime(
            str(value),
            "%H:%M"
        ).time()

    except (
        ValueError,
        TypeError
    ):

        raise ValueError(
            "Start time must be in HH:MM format."
        )


# ==========================================
# Reschedule Booking
# ==========================================

def reschedule_booking(
    booking_id,
    new_date,
    new_start_time,
    current_datetime=None,
    is_member=False
):

    # ======================================
    # 1. Validate Booking ID
    # ======================================

    try:

        booking_id = _validate_booking_id(
            booking_id
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "invalid",
            "booking_id": booking_id,
            "message": str(error)
        }


    # ======================================
    # 2. Find Existing Booking
    # ======================================

    booking = (
        BookingRepository.get_booking_by_id(
            booking_id
        )
    )


    # ======================================
    # Booking Not Found
    # ======================================

    if booking is None:

        return {
            "success": False,
            "status": "not found",
            "booking_id": booking_id,
            "message": (
                f"Booking '{booking_id}' "
                "was not found."
            )
        }


    # ======================================
    # 3. Validate Booking Status
    # ======================================

    if booking.status != "confirmed":

        return {
            "success": False,
            "status": booking.status,
            "booking_id": booking_id,
            "message": (
                f"Booking cannot be rescheduled "
                f"because it is {booking.status}."
            )
        }


    # ======================================
    # 4. Check Rescheduling Limit
    # ======================================

    if booking.rescheduled:

        return {
            "success": False,
            "status": "already rescheduled",
            "booking_id": booking_id,
            "reschedule_allowed": False,
            "message": (
                "This booking has already been "
                "rescheduled once."
            )
        }


    # ======================================
    # 5. Current DateTime
    # ======================================

    if current_datetime is None:

        current_datetime = datetime.now()


    if not isinstance(
        current_datetime,
        datetime
    ):

        return {
            "success": False,
            "status": "invalid",
            "booking_id": booking_id,
            "message": (
                "current_datetime must be "
                "a datetime object."
            )
        }


    # ======================================
    # 6. Original Booking Start
    # ======================================

    original_start_datetime = datetime.combine(

        booking.booking_date,

        booking.start_time
    )


    # ======================================
    # 7. Rescheduling Policy
    #
    # Rescheduling is allowed at least
    # 2 hours before the original slot.
    #
    # Exactly 2 hours before = ALLOWED
    #
    # Example:
    #
    # Booking = 15:00
    # Deadline = 13:00
    #
    # 12:59 -> allowed
    # 13:00 -> allowed
    # 13:01 -> not allowed
    # ======================================

    reschedule_deadline = (
        original_start_datetime
        - timedelta(hours=2)
    )


    if current_datetime > reschedule_deadline:

        return {
            "success": False,
            "status": "too late",
            "booking_id": booking_id,
            "reschedule_allowed": False,
            "message": (
                "Booking can only be rescheduled "
                "at least 2 hours before the "
                "original booking time."
            )
        }


    # ======================================
    # 8. Validate New Date
    # ======================================

    try:

        new_date = _validate_date(
            new_date
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "invalid date",
            "booking_id": booking_id,
            "message": str(error)
        }


    # ======================================
    # 9. Validate New Start Time
    # ======================================

    try:

        new_start_time = _validate_start_time(
            new_start_time
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "invalid time",
            "booking_id": booking_id,
            "message": str(error)
        }


    # ======================================
    # 10. Calculate Original Duration
    # ======================================

    original_start = datetime.combine(

        booking.booking_date,

        booking.start_time
    )

    original_end = datetime.combine(

        booking.booking_date,

        booking.end_time
    )


    duration_minutes = int(

        (
            original_end
            - original_start
        ).total_seconds()
        / 60
    )


    if duration_minutes <= 0:

        return {
            "success": False,
            "status": "invalid duration",
            "booking_id": booking_id,
            "message": (
                "Original booking duration "
                "is invalid."
            )
        }


    # ======================================
    # 11. Check New Slot Availability
    # ======================================

    try:

        availability = check_availability(

            booking_date=new_date,

            start_time=new_start_time,

            duration_minutes=duration_minutes,

            resource_id=(
                booking.resource.resource_id
            ),

            exclude_booking_id=(
                booking.booking_id
            )
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "unavailable",
            "booking_id": booking_id,
            "reschedule_allowed": False,
            "message": str(error)
        }


    # ======================================
    # No Available Slot
    # ======================================

    if not availability:

        return {
            "success": False,
            "status": "unavailable",
            "booking_id": booking_id,
            "reschedule_allowed": False,
            "message": (
                "The requested new time "
                "slot is not available."
            )
        }


    # ======================================
    # 12. Calculate New End Time
    # ======================================

    new_start_datetime = datetime.combine(

        new_date,

        new_start_time
    )


    new_end_datetime = (

        new_start_datetime
        + timedelta(
            minutes=duration_minutes
        )
    )


    new_end_time = (
        new_end_datetime.time()
    )


    # ======================================
    # 13. Calculate New Price
    # ======================================

    try:

        pricing = calculate_price(

            resource_id=(
                booking.resource.resource_id
            ),

            booking_date=new_date,

            start_time=new_start_time,

            duration_minutes=duration_minutes,

            is_member=is_member
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "pricing error",
            "booking_id": booking_id,
            "message": str(error)
        }


    new_price = pricing["final_price"]


    # ======================================
    # 14. Update Booking
    # ======================================

    try:

        updated_booking = (
            BookingRepository.update_booking(

                booking_id=(
                    booking.booking_id
                ),

                booking_date=new_date,

                start_time=new_start_time,

                end_time=new_end_time,

                total_price=new_price,

                rescheduled=True
            )
        )

    except Exception as error:

        return {
            "success": False,
            "status": "update failed",
            "booking_id": booking_id,
            "message": (
                f"Unable to update booking: "
                f"{error}"
            )
        }


    # ======================================
    # 15. Return Updated Booking
    # ======================================

    return {

        "success": True,

        "status": updated_booking.status,

        "booking_id":
            updated_booking.booking_id,

        "customer_id":
            updated_booking.customer.customer_id,

        "resource_id":
            updated_booking.resource.resource_id,

        "new_booking_date":
            str(updated_booking.booking_date),

        "new_start_time":
            updated_booking.start_time.strftime(
                "%H:%M"
            ),

        "new_end_time":
            updated_booking.end_time.strftime(
                "%H:%M"
            ),

        "duration_minutes":
            duration_minutes,

        "total_price":
            float(updated_booking.total_price),

        "rescheduled":
            updated_booking.rescheduled,

        "reschedule_allowed":
            True,

        "message":
            (
                f"Booking "
                f"{updated_booking.booking_id} "
                "has been successfully "
                "rescheduled."
            )
    }