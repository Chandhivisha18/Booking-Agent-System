from datetime import date, time
from uuid import uuid4

import pytest

from backend.database.models import (
    Customer,
    Resource,
    PeakHourWaitlist
)

from backend.database.repositories.waitlist_repository import (
    add_to_waitlist,
    get_waitlist_entries,
    cancel_waitlist_entry,
    get_next_waitlisted_customer
)


TEST_DATE = date(2026, 9, 17)
TEST_TIME = time(19, 0)


@pytest.fixture
def test_data():
    customer = Customer.get(
        Customer.phone == "9988776655"
    )

    resource = Resource.get(
        Resource.resource_id == "BC1"
    )

    # Remove only existing test entries for this customer,
    # resource, date, and time.
    PeakHourWaitlist.delete().where(
        (PeakHourWaitlist.customer == customer)
        & (PeakHourWaitlist.resource == resource)
        & (PeakHourWaitlist.booking_date == TEST_DATE)
        & (PeakHourWaitlist.start_time == TEST_TIME)
    ).execute()

    return customer, resource


def test_add_member_to_waitlist(test_data):
    customer, resource = test_data

    waitlist_id = f"WL-{uuid4().hex[:8].upper()}"

    try:
        entry = add_to_waitlist(
            waitlist_id=waitlist_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=TEST_DATE,
            start_time=TEST_TIME,
            duration_minutes=60,
            is_member=True
        )

        assert entry.waitlist_id == waitlist_id
        assert entry.customer.customer_id == customer.customer_id
        assert entry.resource.resource_id == resource.resource_id
        assert entry.is_member is True
        assert entry.status == "waiting"

    finally:
        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id == waitlist_id
        ).execute()


def test_duplicate_waitlist_request_is_rejected(test_data):
    customer, resource = test_data

    first_id = f"WL-{uuid4().hex[:8].upper()}"
    second_id = f"WL-{uuid4().hex[:8].upper()}"

    try:
        add_to_waitlist(
            waitlist_id=first_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=TEST_DATE,
            start_time=TEST_TIME,
            duration_minutes=60,
            is_member=False
        )

        with pytest.raises(
            ValueError,
            match="already on the waitlist"
        ):
            add_to_waitlist(
                waitlist_id=second_id,
                customer_id=customer.customer_id,
                resource_id=resource.resource_id,
                booking_date=TEST_DATE,
                start_time=TEST_TIME,
                duration_minutes=60,
                is_member=False
            )

    finally:
        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id == first_id
        ).execute()

        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id == second_id
        ).execute()


def test_members_get_priority_over_non_members(test_data):
    customer, resource = test_data

    member_customer = Customer.get(
        Customer.phone == "9871234560"
    )

    # Use a separate slot to avoid conflicts with other tests.
    test_date = date(2026, 9, 18)
    test_time = time(20, 0)

    non_member_id = f"WL-{uuid4().hex[:8].upper()}"
    member_id = f"WL-{uuid4().hex[:8].upper()}"

    try:
        add_to_waitlist(
            waitlist_id=non_member_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=test_date,
            start_time=test_time,
            duration_minutes=60,
            is_member=False
        )

        add_to_waitlist(
            waitlist_id=member_id,
            customer_id=member_customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=test_date,
            start_time=test_time,
            duration_minutes=60,
            is_member=True
        )

        next_customer = get_next_waitlisted_customer(
            resource_id=resource.resource_id,
            booking_date=test_date,
            start_time=test_time
        )

        assert next_customer is not None
        assert next_customer.customer_id == member_customer.customer_id

    finally:
        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id.in_(
                [non_member_id, member_id]
            )
        ).execute()


def test_waitlist_entries_are_ordered_by_membership(test_data):
    customer, resource = test_data

    member_customer = Customer.get(
        Customer.phone == "9871234560"
    )

    test_date = date(2026, 9, 19)
    test_time = time(20, 0)

    non_member_id = f"WL-{uuid4().hex[:8].upper()}"
    member_id = f"WL-{uuid4().hex[:8].upper()}"

    try:
        add_to_waitlist(
            waitlist_id=non_member_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=test_date,
            start_time=test_time,
            duration_minutes=60,
            is_member=False
        )

        add_to_waitlist(
            waitlist_id=member_id,
            customer_id=member_customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=test_date,
            start_time=test_time,
            duration_minutes=60,
            is_member=True
        )

        entries = get_waitlist_entries(
            resource_id=resource.resource_id,
            booking_date=test_date,
            start_time=test_time
        )

        assert len(entries) == 2
        assert entries[0].is_member is True
        assert entries[1].is_member is False

    finally:
        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id.in_(
                [non_member_id, member_id]
            )
        ).execute()


def test_cancel_waitlist_entry(test_data):
    customer, resource = test_data

    waitlist_id = f"WL-{uuid4().hex[:8].upper()}"

    try:
        add_to_waitlist(
            waitlist_id=waitlist_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=TEST_DATE,
            start_time=TEST_TIME,
            duration_minutes=60,
            is_member=False
        )

        cancelled_entry = cancel_waitlist_entry(waitlist_id)

        assert cancelled_entry.status == "cancelled"

        saved_entry = PeakHourWaitlist.get_by_id(waitlist_id)

        assert saved_entry.status == "cancelled"

    finally:
        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id == waitlist_id
        ).execute()


def test_cancelled_entry_cannot_be_cancelled_again(test_data):
    customer, resource = test_data

    waitlist_id = f"WL-{uuid4().hex[:8].upper()}"

    try:
        add_to_waitlist(
            waitlist_id=waitlist_id,
            customer_id=customer.customer_id,
            resource_id=resource.resource_id,
            booking_date=TEST_DATE,
            start_time=TEST_TIME,
            duration_minutes=60,
            is_member=False
        )

        cancel_waitlist_entry(waitlist_id)

        with pytest.raises(
            ValueError,
            match="no longer active"
        ):
            cancel_waitlist_entry(waitlist_id)

    finally:
        PeakHourWaitlist.delete().where(
            PeakHourWaitlist.waitlist_id == waitlist_id
        ).execute()