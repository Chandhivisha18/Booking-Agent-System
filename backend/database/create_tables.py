from backend.database.db import db
from backend.database.models import Customer, Resource, Booking


# Create Database Tables

def create_tables():

    try:
        db.connect(reuse_if_open=True)

        db.create_tables(
            [
                Customer,
                Resource,
                Booking
            ],
            safe=True
        )

        print("Tables created successfully!")

    except Exception as error:

        print("Error while creating tables:")
        print(error)

    finally:

        if not db.is_closed():
            db.close()


# ==========================================
# Run Script
# ==========================================

if __name__ == "__main__":
    create_tables()