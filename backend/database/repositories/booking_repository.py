from backend.database.models import (
    Booking,
    Customer,
    Resource
)


class BookingRepository:

    # ==========================================
    # Get Booking By ID
    # ==========================================

    @staticmethod
    def get_booking_by_id(booking_id):

        return Booking.get_or_none(
            Booking.booking_id == booking_id
        )

    # ==========================================
    # Create Booking
    # ==========================================

    @staticmethod
    def create_booking(
        booking_id,
        customer_id,
        resource_id,
        booking_date,
        start_time,
        end_time,
        status,
        total_price
    ):

        # --------------------------------------
        # Find Customer
        # --------------------------------------

        customer = Customer.get_or_none(
            Customer.customer_id == customer_id
        )

        if customer is None:
            raise ValueError(
                f"Customer not found: {customer_id}"
            )

        # --------------------------------------
        # Find Resource
        # --------------------------------------

        resource = Resource.get_or_none(
            Resource.resource_id == resource_id
        )

        if resource is None:
            raise ValueError(
                f"Resource not found: {resource_id}"
            )

        # --------------------------------------
        # Check Duplicate Booking ID
        # --------------------------------------

        existing_booking = Booking.get_or_none(
            Booking.booking_id == booking_id
        )

        if existing_booking:
            return existing_booking

        # --------------------------------------
        # Create Booking
        # --------------------------------------

        return Booking.create(
            booking_id=booking_id,
            customer=customer,
            resource=resource,
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time,
            status=status,
            total_price=total_price
        )

    # ==========================================
    # Get Customer Bookings
    # ==========================================

    @staticmethod
    def get_customer_bookings(customer_id):

        return list(
            Booking.select()
            .where(
                Booking.customer == customer_id
            )
            .order_by(
                Booking.booking_date,
                Booking.start_time
            )
        )

    # ==========================================
    # Get Resource Bookings
    # ==========================================

    @staticmethod
    def get_resource_bookings(resource_id):

        return list(
            Booking.select()
            .where(
                Booking.resource == resource_id
            )
            .order_by(
                Booking.booking_date,
                Booking.start_time
            )
        )

    # ==========================================
    # Update Booking
    # ==========================================

    @staticmethod
    def update_booking(booking_id, **updates):

        allowed_fields = {
            "booking_date",
            "start_time",
            "end_time",
            "status",
            "total_price",
            "rescheduled"
        }

        for field in updates:
            if field not in allowed_fields:
                raise ValueError(
                    f"Invalid booking field: {field}"
                )

        query = Booking.update(
            **updates
        ).where(
            Booking.booking_id == booking_id
        )

        query.execute()

        return BookingRepository.get_booking_by_id(
            booking_id
        )
    # ==========================================
    # Update Booking Status
    # ==========================================

    @staticmethod
    def update_booking_status(
        booking_id,
        status
    ):

        booking = Booking.get_or_none(
            Booking.booking_id == booking_id
        )

        if booking is None:
            return None

        booking.status = status

        booking.save()

        return booking