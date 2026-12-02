from datetime import datetime, timedelta

from backend.database.repositories.resource_repository import (
    ResourceRepository
)

from backend.database.models import Booking
from backend.tools.policies import (
    is_facility_holiday,
    minimum_duration_for_resource
)


# ==========================================
# Validation Helpers
# ==========================================

def _parse_date(value):

    if value is None:
        raise ValueError(
            "Booking date is required."
        )

    # Accept datetime.date and datetime.datetime
    if hasattr(value, "year") and hasattr(value, "month"):

        # datetime object -> date
        if isinstance(value, datetime):
            return value.date()

        return value

    try:
        return datetime.strptime(
            str(value),
            "%Y-%m-%d"
        ).date()

    except (ValueError, TypeError):

        raise ValueError(
            "Date must be in YYYY-MM-DD format."
        )


def _parse_time(value):

    if value is None:
        raise ValueError(
            "Start time is required."
        )

    # Accept datetime.time
    if hasattr(value, "hour") and hasattr(value, "minute"):
        return value

    try:
        return datetime.strptime(
            str(value),
            "%H:%M"
        ).time()

    except (ValueError, TypeError):

        raise ValueError(
            "Start time must be in HH:MM format."
        )


# ==========================================
# Opening Hours
# ==========================================

def _parse_opening_hours(opening_hours):

    if not opening_hours:
        raise ValueError(
            "Resource opening hours are not configured."
        )

    try:

        open_time, close_time = (
            opening_hours.split("-")
        )

        open_time = datetime.strptime(
            open_time.strip(),
            "%H:%M"
        ).time()

        close_time = datetime.strptime(
            close_time.strip(),
            "%H:%M"
        ).time()

        return open_time, close_time

    except (ValueError, AttributeError):

        raise ValueError(
            "Invalid opening hours format."
        )


# ==========================================
# Availability
# ==========================================

def check_availability(
    booking_date,
    start_time,
    duration_minutes,
    resource_type=None,
    resource_id=None,
    exclude_booking_id=None
):

    # ======================================
    # 1. Validate Date
    # ======================================

    booking_date = _parse_date(
        booking_date
    )

    if is_facility_holiday(booking_date):
        raise ValueError(
            f"The facility is closed on {booking_date}."
        )


    # ======================================
    # 2. Validate Start Time
    # ======================================

    start_time = _parse_time(
        start_time
    )


    # ======================================
    # 3. Validate Duration
    # ======================================

    if duration_minutes is None:
        raise ValueError(
            "Duration is required."
        )

    # bool is technically an int in Python.
    # Therefore explicitly reject True / False.

    if isinstance(
        duration_minutes,
        bool
    ):
        raise ValueError(
            "Duration must be an integer."
        )

    if not isinstance(
        duration_minutes,
        int
    ):
        raise ValueError(
            "Duration must be an integer."
        )

    if duration_minutes <= 0:
        raise ValueError(
            "Duration must be greater than zero."
        )


    # ======================================
    # 4. Calculate Start / End Datetime
    # ======================================

    start_datetime = datetime.combine(
        booking_date,
        start_time
    )

    end_datetime = (
        start_datetime
        + timedelta(
            minutes=duration_minutes
        )
    )

    end_time = end_datetime.time()


    # ======================================
    # 5. Find Resources
    # ======================================

    if resource_id:

        resource = (
            ResourceRepository.get_resource_by_id(
                resource_id
            )
        )

        # ----------------------------------
        # Invalid Resource
        # ----------------------------------

        if resource is None:
            raise ValueError(
                f"Resource not found: {resource_id}"
            )

        resources = [resource]

    elif resource_type:

        resources = (
            ResourceRepository
            .get_resources_by_type(
                resource_type
            )
        )

    else:

        resources = (
            ResourceRepository
            .get_all_resources()
        )


    # ======================================
    # 6. Check Each Resource
    # ======================================

    available_resources = []


    for resource in resources:

        minimum_duration = minimum_duration_for_resource(
            resource
        )

        if duration_minutes < minimum_duration:
            raise ValueError(
                f"{resource.name} requires a minimum booking "
                f"duration of {minimum_duration} minutes."
            )

        # ==================================
        # Parse Opening Hours
        # ==================================

        open_time, close_time = (
            _parse_opening_hours(
                resource.opening_hours
            )
        )


        # ==================================
        # Convert Opening Hours to Datetime
        # ==================================

        opening_datetime = datetime.combine(
            booking_date,
            open_time
        )

        closing_datetime = datetime.combine(
            booking_date,
            close_time
        )


        # ==================================
        # Check Opening Hours
        # ==================================

        if start_datetime < opening_datetime:

            raise ValueError(
                f"Booking starts before opening "
                f"time for resource "
                f"{resource.resource_id}."
            )


        if end_datetime > closing_datetime:

            raise ValueError(
                f"Booking ends after closing "
                f"time for resource "
                f"{resource.resource_id}."
            )


        # ==================================
        # Existing Confirmed Bookings
        # ==================================

        existing_bookings = (
            Booking.select()
            .where(
                (Booking.resource == resource.resource_id)
                &
                (Booking.booking_date == booking_date)
                &
                (Booking.status == "confirmed")
            )
        )


        conflict_found = False


        # ==================================
        # Check Booking Conflicts
        # ==================================

        for booking in existing_bookings:

            # ----------------------------------
            # Exclude Current Booking
            #
            # Required during rescheduling.
            #
            # Example:
            #
            # BKG1001
            # 18:00 - 19:00
            #
            # Reschedule BKG1001 to:
            # 19:00 - 20:00
            #
            # Without this condition, BKG1001
            # could conflict with itself.
            # ----------------------------------

            if (
                exclude_booking_id is not None
                and booking.booking_id
                == exclude_booking_id
            ):

                continue


            # ----------------------------------
            # Existing Booking Start
            # ----------------------------------

            existing_start = datetime.combine(
                booking.booking_date,
                booking.start_time
            )


            # ----------------------------------
            # Existing Booking End
            # ----------------------------------

            existing_end = datetime.combine(
                booking.booking_date,
                booking.end_time
            )


            # ----------------------------------
            # Requested Booking Start
            # ----------------------------------

            requested_start = start_datetime


            # ----------------------------------
            # Requested Booking End
            # ----------------------------------

            requested_end = end_datetime


            # ==================================
            # 10 Minute Buffer
            # ==================================
            #
            # Turf policy requires a 10-minute
            # buffer after every confirmed booking.
            #
            # Example:
            #
            # Existing booking:
            # 10:00 - 11:00
            #
            # Buffer:
            # 11:00 - 11:10
            #
            # Therefore:
            #
            # New booking:
            # 11:00 - 12:00
            #
            # NOT allowed.
            #
            # New booking:
            # 11:10 - 12:10
            #
            # Allowed.
            #
            # We extend ONLY the existing booking
            # end time for conflict checking.
            # ==================================

            buffered_existing_end = (
                existing_end
                + timedelta(minutes=10)
            )


            # ==================================
            # Check Overlap + Buffer
            # ==================================
            #
            # Conflict exists when:
            #
            # requested_start
            #       <
            # buffered_existing_end
            #
            # AND
            #
            # requested_end
            #       >
            # existing_start
            #
            # Example:
            #
            # Existing:
            # 10:00 - 11:00
            #
            # Buffer:
            # 11:00 - 11:10
            #
            # Requested:
            # 11:00 - 12:00
            #
            # 11:00 < 11:10 -> True
            #
            # 12:00 > 10:00 -> True
            #
            # Therefore conflict = True.
            #
            # --------------------------------
            #
            # Requested:
            # 11:10 - 12:10
            #
            # 11:10 < 11:10 -> False
            #
            # Therefore no conflict.
            # ==================================

            if (
                requested_start < buffered_existing_end
                and requested_end > existing_start
            ):

                conflict_found = True

                break


        # ==================================
        # Resource Available
        # ==================================

        if not conflict_found:

            available_resources.append({

                "resource_id":
                    resource.resource_id,

                "name":
                    resource.name,

                "type":
                    resource.type,

                "capacity":
                    resource.capacity,

                "hourly_rate":
                    float(resource.hourly_rate),

                "opening_hours":
                    resource.opening_hours,

                "start_time":
                    start_time.strftime(
                        "%H:%M"
                    ),

                "end_time":
                    end_time.strftime(
                        "%H:%M"
                    )
            })


    # ======================================
    # 7. Return Available Resources
    # ======================================

    return available_resources