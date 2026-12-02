from backend.database.repositories.booking_repository import (
    BookingRepository
)


# ==========================================
# Test Get Booking
# ==========================================

booking = BookingRepository.get_booking_by_id(
    "BKG1001"
)

print("\n--- Get Booking ---")

if booking:

    print("Booking ID:", booking.booking_id)
    print("Customer ID:", booking.customer.customer_id)
    print("Resource ID:", booking.resource.resource_id)
    print("Date:", booking.booking_date)
    print("Start:", booking.start_time)
    print("End:", booking.end_time)
    print("Status:", booking.status)
    print("Total Price:", booking.total_price)

else:

    print("Booking not found")


# ==========================================
# Test Customer Bookings
# ==========================================

customer_bookings = (
    BookingRepository.get_customer_bookings(
        booking.customer.customer_id
    )
    if booking
    else []
)

print("\n--- Customer Bookings ---")

for item in customer_bookings:

    print(
        item.booking_id,
        "|",
        item.booking_date,
        "|",
        item.start_time,
        "-",
        item.end_time,
        "|",
        item.status
    )


# ==========================================
# Test Resource Bookings
# ==========================================

resource_bookings = (
    BookingRepository.get_resource_bookings(
        booking.resource.resource_id
    )
    if booking
    else []
)

print("\n--- Resource Bookings ---")

for item in resource_bookings:

    print(
        item.booking_id,
        "|",
        item.booking_date,
        "|",
        item.start_time,
        "-",
        item.end_time,
        "|",
        item.status
    )