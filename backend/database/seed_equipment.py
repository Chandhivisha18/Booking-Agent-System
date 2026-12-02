from backend.database.db import db
from backend.database.models import Equipment


equipment_data = [
    {
        "equipment_id": "EQ-FB",
        "name": "Football",
        "type": "football",
        "quantity": 10,
        "rental_price": 100,
        "refundable_deposit": 500,
        "available": True
    },
    {
        "equipment_id": "EQ-BR",
        "name": "Badminton Racket",
        "type": "badminton_racket",
        "quantity": 10,
        "rental_price": 50,
        "refundable_deposit": 0,
        "available": True
    },
    {
        "equipment_id": "EQ-SC",
        "name": "Shuttlecock",
        "type": "shuttlecock",
        "quantity": 50,
        "rental_price": 20,
        "refundable_deposit": 0,
        "available": True
    },
    {
        "equipment_id": "EQ-TR",
        "name": "Tennis Racket",
        "type": "tennis_racket",
        "quantity": 6,
        "rental_price": 100,
        "refundable_deposit": 0,
        "available": True
    },
    {
        "equipment_id": "EQ-TB",
        "name": "Tennis Balls",
        "type": "tennis_balls",
        "quantity": 10,
        "rental_price": 150,
        "refundable_deposit": 0,
        "available": True
    }
]


def seed_equipment():

    db.connect(reuse_if_open=True)

    for item in equipment_data:

        Equipment.get_or_create(
            equipment_id=item["equipment_id"],
            defaults={
                "name": item["name"],
                "type": item["type"],
                "quantity": item["quantity"],
                "rental_price": item["rental_price"],
                "refundable_deposit": item["refundable_deposit"],
                "available": item["available"]
            }
        )

    print("Equipment seeded successfully.")


if __name__ == "__main__":
    seed_equipment()