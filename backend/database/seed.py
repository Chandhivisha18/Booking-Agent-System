import csv
import json
from pathlib import Path
from datetime import datetime, timedelta

from backend.database.db import db
from backend.database.models import Customer, Resource, Booking


# ==========================================
# Paths
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data"

RESOURCES_FILE = DATA_DIR / "resources.json"
BOOKINGS_FILE = DATA_DIR / "bookings_seed.json"
CUSTOMERS_FILE = DATA_DIR / "customers.csv"


# ==========================================
# Load JSON
# ==========================================

def load_json(file_path):

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


# ==========================================
# Validate Resource
# ==========================================

def validate_resource(resource):

    required_fields = [
        "resource_id",
        "name",
        "type",
        "capacity",
        "hourly_rate",
        "open_time",
        "close_time"
    ]

    for field in required_fields:

        if field not in resource:
            raise ValueError(
                f"Resource missing required field: {field}"
            )


# ==========================================
# Validate Booking
# ==========================================

def validate_booking(booking):

    required_fields = [
        "booking_id",
        "resource_id",
        "date",
        "start_time",
        "duration_mins",
        "customer_name",
        "phone",
        "status"
    ]

    for field in required_fields:

        if field not in booking:
            raise ValueError(
                f"Booking missing required field: {field}"
            )


# ==========================================
# Load Resources
# ==========================================

def seed_resources():

    resources = load_json(RESOURCES_FILE)

    inserted = 0
    skipped = 0

    for data in resources:

        validate_resource(data)

        resource_id = data["resource_id"]

        existing = Resource.get_or_none(
            Resource.resource_id == resource_id
        )

        if existing:

            skipped += 1
            continue

        opening_hours = (
            f'{data["open_time"]}-{data["close_time"]}'
        )

        Resource.create(
            resource_id=resource_id,
            name=data["name"],
            type=data["type"],
            capacity=data["capacity"],
            hourly_rate=data["hourly_rate"],
            opening_hours=opening_hours
        )

        inserted += 1

    print(
        f"Resources: {inserted} inserted, "
        f"{skipped} skipped"
    )


# ==========================================
# Load Customers
# ==========================================

def seed_customers():

    inserted = 0
    skipped = 0

    with open(
        CUSTOMERS_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        for index, data in enumerate(reader, start=1):

            name = data["customer_name"].strip()
            phone = data["phone"].strip()

            if not name:
                raise ValueError("Customer name cannot be empty")

            if not phone:
                raise ValueError("Customer phone cannot be empty")

            existing = Customer.get_or_none(
                Customer.phone == phone
            )

            if existing:

                skipped += 1
                continue

            customer_id = f"CUST{index:03d}"

            Customer.create(
                customer_id=customer_id,
                name=name,
                phone=phone
            )

            inserted += 1

    print(
        f"Customers: {inserted} inserted, "
        f"{skipped} skipped"
    )


# ==========================================
# Load Bookings
# ==========================================

def seed_bookings():

    bookings = load_json(BOOKINGS_FILE)

    inserted = 0
    skipped = 0

    for data in bookings:

        validate_booking(data)

        booking_id = data["booking_id"]

        # ----------------------------------
        # Repeat-safe check
        # ----------------------------------

        existing = Booking.get_or_none(
            Booking.booking_id == booking_id
        )

        if existing:

            skipped += 1
            continue

        # ----------------------------------
        # Find Customer
        # ----------------------------------

        customer = Customer.get_or_none(
            Customer.phone == data["phone"]
        )

        if not customer:

            raise ValueError(
                f"Customer not found for phone: "
                f"{data['phone']}"
            )

        # ----------------------------------
        # Find Resource
        # ----------------------------------

        resource = Resource.get_or_none(
            Resource.resource_id == data["resource_id"]
        )

        if not resource:

            raise ValueError(
                f"Resource not found: "
                f"{data['resource_id']}"
            )

        # ----------------------------------
        # Parse Date
        # ----------------------------------

        booking_date = datetime.strptime(
            data["date"],
            "%Y-%m-%d"
        ).date()

        # ----------------------------------
        # Parse Start Time
        # ----------------------------------

        start_time = datetime.strptime(
            data["start_time"],
            "%H:%M"
        )

        # ----------------------------------
        # Calculate End Time
        # ----------------------------------

        end_time = start_time + timedelta(
            minutes=data["duration_mins"]
        )

        # ----------------------------------
        # Create Booking
        # ----------------------------------

        Booking.create(
            booking_id=booking_id,
            customer=customer,
            resource=resource,
            booking_date=booking_date,
            start_time=start_time.time(),
            end_time=end_time.time(),
            status=data["status"],
            total_price=0
        )

        inserted += 1

    print(
        f"Bookings: {inserted} inserted, "
        f"{skipped} skipped"
    )


# ==========================================
# Seed Everything
# ==========================================

def seed_database():

    try:

        db.connect(reuse_if_open=True)

        with db.atomic():

            seed_resources()
            seed_customers()
            seed_bookings()

        print("Database seeding completed successfully!")

    except Exception as error:

        print("Database seeding failed!")
        print(error)

    finally:

        if not db.is_closed():
            db.close()


# ==========================================
# Run
# ==========================================

if __name__ == "__main__":
    seed_database()