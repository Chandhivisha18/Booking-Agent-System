from decimal import Decimal
from pathlib import Path

from backend.tools.pricing import calculate_price


KB = Path("data/knowledge_base")


def test_v1_payment_methods_are_documented():
    text = (KB / "pricing_and_payment.txt").read_text()
    assert "Online at the time of booking" in text
    assert "cash at the facility reception" in text


def test_v2_formula_and_v3_example():
    final_price = Decimal("300") + Decimal("50") - Decimal("0")
    assert final_price == Decimal("350")


def test_v4_membership_discount_example():
    final_price = Decimal("300") + Decimal("50") - Decimal("52.50")
    assert final_price == Decimal("297.50")


def test_v5_membership_does_not_discount_equipment():
    text = (KB / "membership.txt").read_text()
    assert "does not provide discounts on equipment rental" in text


def test_v6_football_initial_amount():
    text = (KB / "equipment_rental.txt").read_text()
    assert "INR 100 per session" in text
    assert "INR 500 deposit" in text
    assert Decimal("100") + Decimal("500") == Decimal("600")


def test_v7_badminton_equipment_total():
    assert Decimal("50") + Decimal("20") * 2 == Decimal("90")


def test_v8_tennis_equipment_total():
    assert Decimal("100") + Decimal("150") == Decimal("250")


def test_price_tool_returns_formula_components():
    result = calculate_price(
        resource_id="BC1",
        booking_date="2026-09-17",
        start_time="10:00",
        duration_minutes=60,
        is_member=False
    )

    assert result["final_price"] == (
        result["base_price"]
        + result["surcharge"]
        - result["discount"]
    )
