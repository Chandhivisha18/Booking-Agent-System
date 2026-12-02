from backend.database.repositories.waitlist_repository import (
    get_waitlist_entries,
    get_customer_waitlist_entries,
    offer_waitlist_entry
)


def get_next_waitlisted_customer(
    resource_id,
    booking_date,
    start_time
):
    """
    Return the next eligible waitlisted customer
    for a released booking slot.

    Priority:
    1. Members first
    2. Non-members next
    3. Earlier requests first within each category
    """

    entries = get_waitlist_entries(
        resource_id=resource_id,
        booking_date=booking_date,
        start_time=start_time
    )

    if not entries:
        return None

    return entries[0]


def get_waitlist_status(phone):
    entries = get_customer_waitlist_entries(phone)

    return {
        "success": True,
        "phone": phone,
        "entries": [
            {
                "waitlist_id": entry.waitlist_id,
                "resource_id": entry.resource.resource_id,
                "booking_date": str(entry.booking_date),
                "start_time": entry.start_time.strftime("%H:%M"),
                "duration_minutes": entry.duration_minutes,
                "is_member": entry.is_member,
                "status": entry.status
            }
            for entry in entries
        ]
    }


def allocate_waitlist_slot(resource_id, booking_date, start_time):
    entry = offer_waitlist_entry(
        resource_id=resource_id,
        booking_date=booking_date,
        start_time=start_time
    )

    if entry is None:
        return {
            "success": True,
            "status": "no eligible entry",
            "waitlist_entry": None,
            "message": "No eligible waitlist entry was found."
        }

    return {
        "success": True,
        "status": "offered",
        "waitlist_entry": {
            "waitlist_id": entry.waitlist_id,
            "customer_id": entry.customer.customer_id,
            "customer_name": entry.customer.name,
            "resource_id": entry.resource.resource_id,
            "booking_date": str(entry.booking_date),
            "start_time": entry.start_time.strftime("%H:%M"),
            "duration_minutes": entry.duration_minutes,
            "is_member": entry.is_member
        },
        "message": (
            "The highest-priority waitlist entry was offered the "
            "released slot. No booking was confirmed."
        )
    }