from backend.database.models import (
    Equipment,
    EquipmentRental
)


class EquipmentRepository:

    # ==========================================
    # Equipment
    # ==========================================

    @staticmethod
    def get_equipment_by_id(equipment_id):

        return (
            Equipment
            .select()
            .where(
                Equipment.equipment_id == equipment_id
            )
            .first()
        )

    # ==========================================
    # Get all equipment
    # ==========================================

    @staticmethod
    def get_all_equipment():

        return list(
            Equipment
            .select()
            .order_by(
                Equipment.name
            )
        )

    # ==========================================
    # Create Equipment Rental
    # ==========================================

    @staticmethod
    def create_rental(
        rental_id,
        booking_id,
        equipment_id,
        quantity,
        rental_price,
        refundable_deposit
    ):

        return EquipmentRental.create(
            rental_id=rental_id,
            booking=booking_id,
            equipment=equipment_id,
            quantity=quantity,
            rental_price=rental_price,
            refundable_deposit=refundable_deposit,
            status="active"
        )

    # ==========================================
    # Get Rentals For Equipment
    # ==========================================

    @staticmethod
    def get_equipment_rentals(equipment_id):

        return list(
            EquipmentRental
            .select()
            .where(
                (EquipmentRental.equipment == equipment_id)
                &
                (EquipmentRental.status == "active")
            )
        )

    # ==========================================
    # Get Rental By ID
    # ==========================================

    @staticmethod
    def get_rental_by_id(rental_id):

        return (
            EquipmentRental
            .select()
            .where(
                EquipmentRental.rental_id == rental_id
            )
            .first()
        )

    # ==========================================
    # Get Rentals For Booking
    # ==========================================

    @staticmethod
    def get_booking_rentals(booking_id):

        return list(
            EquipmentRental
            .select()
            .where(
                EquipmentRental.booking == booking_id
            )
        )