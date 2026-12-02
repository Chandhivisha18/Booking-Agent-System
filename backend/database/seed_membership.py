from datetime import date

from backend.database.db import db
from backend.database.models import Membership


def seed_membership():

    db.connect(reuse_if_open=True)

    Membership.get_or_create(
        membership_id="MEM1001",
        defaults={
            "customer": "CUST001",
            "membership_type": "Premium",
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 12, 31),
            "active": True
        }
    )

    print("Membership seeded successfully.")


if __name__ == "__main__":
    seed_membership()