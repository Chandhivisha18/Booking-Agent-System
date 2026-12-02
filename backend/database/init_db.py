from backend.database.db import db

from backend.database.models import (
    Customer,
    Membership,
    Resource,
    Booking,
    PeakHourWaitlist,
    Equipment,
    EquipmentRental
)


def initialize_tables():
    db.connect(reuse_if_open=True)

    db.create_tables(
        [
            Customer,
            Membership,
            Resource,
            Booking,
            PeakHourWaitlist,
            Equipment,
            EquipmentRental
        ],
        safe=True
    )

    db.close()


if __name__ == "__main__":
    initialize_tables()
    print("All database tables are ready.")