import pytest

from backend.tools.equipment_rental import (
    validate_quantity,
    calculate_rental_price,
    check_equipment_availability,
    rent_equipment
)

from backend.database.models import (
    EquipmentRental,
    Booking
)


# ============================================================
# Quantity Validation
# ============================================================

def test_valid_quantity():

    result = validate_quantity(2)

    assert result == 2


def test_zero_quantity():

    with pytest.raises(ValueError):

        validate_quantity(0)


def test_negative_quantity():

    with pytest.raises(ValueError):

        validate_quantity(-1)


def test_invalid_quantity():

    with pytest.raises(ValueError):

        validate_quantity("2")


# ============================================================
# Pricing
# ============================================================

def test_football_rental_price():

    result = calculate_rental_price(
        equipment_id="EQ-FB",
        quantity=1
    )

    assert result["rental_price"] == 100
    assert result["refundable_deposit"] == 500
    assert result["total_amount"] == 600


def test_multiple_football_rental_price():

    result = calculate_rental_price(
        equipment_id="EQ-FB",
        quantity=2
    )

    assert result["rental_price"] == 200
    assert result["refundable_deposit"] == 1000
    assert result["total_amount"] == 1200


# ============================================================
# Equipment Availability
# ============================================================

def test_equipment_available_for_booking():

    result = check_equipment_availability(
        equipment_id="EQ-FB",
        booking_id="BKG1001",
        quantity=1
    )

    assert result["available"] is True
    assert result["requested_quantity"] == 1


def test_equipment_not_found():

    with pytest.raises(ValueError):

        check_equipment_availability(
            equipment_id="EQ999",
            booking_id="BKG1001",
            quantity=1
        )


# ============================================================
# Equipment Rental
# ============================================================

def test_rent_equipment_success():

    result = rent_equipment(
        booking_id="BKG1001",
        equipment_id="EQ-FB",
        quantity=1
    )

    assert result["success"] is True
    assert result["status"] == "confirmed"
    assert result["equipment_id"] == "EQ-FB"
    assert result["quantity"] == 1
    assert result["rental_price"] == 100
    assert result["refundable_deposit"] == 500
    assert result["total_amount"] == 600

    rental_id = result["rental_id"]

    rental = (
        EquipmentRental
        .get_by_id(rental_id)
    )

    assert rental.booking.booking_id == "BKG1001"
    assert rental.equipment.equipment_id == "EQ-FB"

    # Cleanup test data
    rental.delete_instance()


def test_booking_not_found():

    result = rent_equipment(
        booking_id="BKG999999",
        equipment_id="EQ-FB",
        quantity=1
    )

    assert result["success"] is False
    assert result["status"] == "not found"


def test_equipment_not_found():

    result = rent_equipment(
        booking_id="BKG1001",
        equipment_id="EQ999",
        quantity=1
    )

    assert result["success"] is False
    assert result["status"] == "not found"