from backend.database.models import (
    PeakHourWaitlist,
    Customer,
    Resource
)
from backend.database.repositories.customer_repository import (
    CustomerRepository
)


def add_to_waitlist(
    waitlist_id,
    customer_id,
    resource_id,
    booking_date,
    start_time,
    duration_minutes,
    is_member=False
):
    """
    Add a customer to the peak-hour waitlist.
    """

    customer = Customer.get_or_none(
        Customer.customer_id == customer_id
    )

    if customer is None:
        raise ValueError("Customer not found.")

    resource = Resource.get_or_none(
        Resource.resource_id == resource_id
    )

    if resource is None:
        raise ValueError("Resource not found.")

    existing_entry = PeakHourWaitlist.get_or_none(
        (
            PeakHourWaitlist.customer == customer
        )
        & (
            PeakHourWaitlist.resource == resource
        )
        & (
            PeakHourWaitlist.booking_date == booking_date
        )
        & (
            PeakHourWaitlist.start_time == start_time
        )
        & (
            PeakHourWaitlist.status == "waiting"
        )
    )

    if existing_entry is not None:
        raise ValueError(
            "Customer is already on the waitlist for this slot."
        )

    return PeakHourWaitlist.create(
        waitlist_id=waitlist_id,
        customer=customer,
        resource=resource,
        booking_date=booking_date,
        start_time=start_time,
        duration_minutes=duration_minutes,
        is_member=is_member,
        status="waiting"
    )


def get_waitlist_entries(
    resource_id,
    booking_date,
    start_time
):
    """
    Return waiting customers ordered by priority.

    Members receive priority over non-members.
    Earlier requests are served first within
    the same membership category.
    """

    query = (
        PeakHourWaitlist
        .select()
        .where(
            (
                PeakHourWaitlist.resource == resource_id
            )
            & (
                PeakHourWaitlist.booking_date == booking_date
            )
            & (
                PeakHourWaitlist.start_time == start_time
            )
            & (
                PeakHourWaitlist.status == "waiting"
            )
        )
        .order_by(
            PeakHourWaitlist.is_member.desc(),
            PeakHourWaitlist.created_at.asc()
        )
    )

    return list(query)

def get_next_waitlisted_customer(
    resource_id,
    booking_date,
    start_time
):
    """
    Return the customer who should receive the next available slot.

    Members have priority over non-members.
    Within the same membership group, earlier waitlist entries
    are selected first.
    """

    entries = get_waitlist_entries(
        resource_id=resource_id,
        booking_date=booking_date,
        start_time=start_time
    )

    if not entries:
        return None

    return entries[0].customer  


def get_customer_waitlist_entries(phone):
    customer = CustomerRepository.get_customer_by_phone(phone)

    if customer is None:
        return []

    return list(
        PeakHourWaitlist
        .select()
        .where(
            PeakHourWaitlist.customer == customer
        )
        .order_by(
            PeakHourWaitlist.created_at.desc()
        )
    )


def offer_waitlist_entry(
    resource_id,
    booking_date,
    start_time
):
    entries = get_waitlist_entries(
        resource_id=resource_id,
        booking_date=booking_date,
        start_time=start_time
    )

    if not entries:
        return None

    entry = entries[0]
    entry.status = "offered"
    entry.save()
    return entry
def cancel_waitlist_entry(waitlist_id):
    """
    Cancel a waitlist request.
    """

    entry = PeakHourWaitlist.get_or_none(
        PeakHourWaitlist.waitlist_id == waitlist_id
    )

    if entry is None:
        raise ValueError("Waitlist entry not found.")

    if entry.status != "waiting":
        raise ValueError(
            "This waitlist entry is no longer active."
        )

    entry.status = "cancelled"
    entry.save()

    return entry