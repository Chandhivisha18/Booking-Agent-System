from datetime import datetime
from decimal import Decimal

from backend.database.db import db
from backend.database.models import Booking
from backend.database.repositories.equipment_repository import (
    EquipmentRepository
)


# ============================================================
# ID Generator
# ============================================================

def _generate_rental_id():

    last_rental = (
        EquipmentRepository
        .get_rental_by_id("ER1000")
    )

    if last_rental is None:
        return "ER1001"

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    return f"ER{timestamp}"


# ============================================================
# Validate Quantity
# ============================================================

def validate_quantity(quantity):

    if isinstance(quantity, bool):
        raise ValueError(
            "Quantity must be a positive integer."
        )

    if not isinstance(quantity, int):
        raise ValueError(
            "Quantity must be a positive integer."
        )

    if quantity <= 0:
        raise ValueError(
            "Quantity must be greater than zero."
        )

    return quantity


# ============================================================
# Check Equipment Availability
# ============================================================

def check_equipment_availability(
    equipment_id,
    booking_id,
    quantity
):

    quantity = validate_quantity(quantity)

    equipment = EquipmentRepository.get_equipment_by_id(
        equipment_id
    )

    if equipment is None:
        raise ValueError(
            "Equipment not found."
        )

    if not equipment.available:
        raise ValueError(
            "Equipment is currently unavailable."
        )

    booking = (
        Booking
        .select()
        .where(
            Booking.booking_id == booking_id
        )
        .first()
    )

    if booking is None:
        raise ValueError(
            "Booking not found."
        )

    if booking.status != "confirmed":
        raise ValueError(
            "Equipment can only be rented for a confirmed booking."
        )

    rentals = EquipmentRepository.get_equipment_rentals(
        equipment_id
    )

    # ------------------------------------------
    # Find quantity already reserved during
    # the same booking time period
    # ------------------------------------------

    reserved_quantity = 0

    for rental in rentals:

        rental_booking = rental.booking

        # Ignore the same booking because the caller
        # may already have an existing rental.
        if rental_booking.booking_id == booking_id:
            reserved_quantity += rental.quantity
            continue

        if rental_booking.status != "confirmed":
            continue

        if rental_booking.booking_date != booking.booking_date:
            continue

        # Time overlap
        existing_start = rental_booking.start_time
        existing_end = rental_booking.end_time

        requested_start = booking.start_time
        requested_end = booking.end_time

        overlaps = (
            requested_start < existing_end
            and requested_end > existing_start
        )

        if overlaps:
            reserved_quantity += rental.quantity

    available_quantity = (
        equipment.quantity - reserved_quantity
    )

    if quantity > available_quantity:
        raise ValueError(
            f"Only {available_quantity} unit(s) of "
            f"{equipment.name} are available."
        )

    return {
        "available": True,
        "equipment_id": equipment.equipment_id,
        "equipment_name": equipment.name,
        "requested_quantity": quantity,
        "available_quantity": available_quantity
    }


# ============================================================
# Calculate Rental Price
# ============================================================

def calculate_rental_price(
    equipment_id,
    quantity
):

    quantity = validate_quantity(quantity)

    equipment = EquipmentRepository.get_equipment_by_id(
        equipment_id
    )

    if equipment is None:
        raise ValueError(
            "Equipment not found."
        )

    rental_price = (
        Decimal(str(equipment.rental_price))
        * quantity
    )

    refundable_deposit = (
        Decimal(str(equipment.refundable_deposit))
        * quantity
    )

    total_amount = (
        rental_price + refundable_deposit
    )

    return {
        "equipment_id": equipment.equipment_id,
        "equipment_name": equipment.name,
        "quantity": quantity,
        "rental_price": rental_price,
        "refundable_deposit": refundable_deposit,
        "total_amount": total_amount
    }


# ============================================================
# Rent Equipment
# ============================================================

def rent_equipment(
    booking_id,
    equipment_id,
    quantity
):

    # ------------------------------------------
    # Validate booking
    # ------------------------------------------

    if not booking_id:
        return {
            "success": False,
            "status": "invalid",
            "message": "Booking ID is required."
        }

    booking = (
        Booking
        .select()
        .where(
            Booking.booking_id == booking_id
        )
        .first()
    )

    if booking is None:
        return {
            "success": False,
            "status": "not found",
            "booking_id": booking_id,
            "message": "Booking not found."
        }

    if booking.status != "confirmed":
        return {
            "success": False,
            "status": booking.status,
            "booking_id": booking_id,
            "message": (
                "Equipment can only be rented "
                "for a confirmed booking."
            )
        }

    # ------------------------------------------
    # Validate equipment
    # ------------------------------------------

    equipment = EquipmentRepository.get_equipment_by_id(
        equipment_id
    )

    if equipment is None:
        return {
            "success": False,
            "status": "not found",
            "equipment_id": equipment_id,
            "message": "Equipment not found."
        }

    # ------------------------------------------
    # Validate quantity
    # ------------------------------------------

    try:
        quantity = validate_quantity(quantity)
    except ValueError as error:

        return {
            "success": False,
            "status": "invalid",
            "message": str(error)
        }

    # ------------------------------------------
    # Check availability
    # ------------------------------------------

    try:

        availability = check_equipment_availability(
            equipment_id=equipment_id,
            booking_id=booking_id,
            quantity=quantity
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "unavailable",
            "equipment_id": equipment_id,
            "message": str(error)
        }

    # ------------------------------------------
    # Calculate rental price
    # ------------------------------------------

    try:

        price = calculate_rental_price(
            equipment_id=equipment_id,
            quantity=quantity
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "invalid",
            "equipment_id": equipment_id,
            "message": str(error)
        }

    # ------------------------------------------
    # Generate rental ID
    # ------------------------------------------

    rental_id = _generate_rental_id()

    # ------------------------------------------
    # Database transaction
    # ------------------------------------------

    try:

        with db.atomic():

            rental = EquipmentRepository.create_rental(
                rental_id=rental_id,
                booking_id=booking_id,
                equipment_id=equipment_id,
                quantity=quantity,
                rental_price=price["rental_price"],
                refundable_deposit=price[
                    "refundable_deposit"
                ]
            )

    except Exception as error:

        return {
            "success": False,
            "status": "error",
            "message": (
                f"Unable to create equipment rental: {error}"
            )
        }

    # ------------------------------------------
    # Return confirmation
    # ------------------------------------------

    return {
        "success": True,
        "status": "confirmed",
        "rental_id": rental.rental_id,
        "booking_id": booking_id,
        "equipment_id": equipment.equipment_id,
        "equipment_name": equipment.name,
        "quantity": quantity,
        "rental_price": float(
            price["rental_price"]
        ),
        "refundable_deposit": float(
            price["refundable_deposit"]
        ),
        "total_amount": float(
            price["total_amount"]
        ),
        "message": (
            "Equipment rental created successfully."
        )
    }