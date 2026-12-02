from datetime import date, timedelta

import pytest

from backend.tools.membership import (
    check_membership,
    get_membership,
    get_membership_discount
)

from backend.database.models import Membership


def test_active_membership():

    result = check_membership("9876543210")

    assert result["success"] is True

    if result["status"] == "active":
        assert result["is_member"] is True
        assert result["discount_percentage"] == 15


def test_customer_not_found():

    result = check_membership("9999999999")

    assert result["success"] is False
    assert result["status"] == "not found"
    assert result["is_member"] is False


def test_invalid_phone():

    with pytest.raises(ValueError):

        check_membership("98765abc10")


def test_wrong_phone_length():

    with pytest.raises(ValueError):

        check_membership("12345")


def test_empty_phone():

    with pytest.raises(ValueError):

        check_membership("")


def test_none_phone():

    with pytest.raises(ValueError):

        check_membership(None)


def test_membership_discount():

    result = get_membership_discount(
        "9876543210"
    )

    assert result["success"] is True

    if result["is_member"]:
        assert result["discount_percentage"] == 15