from datetime import date, datetime, timedelta, timezone

from backend.agent.planner import plan_message
from backend.agent.session import ConversationState, SessionStore


def test_aa_multi_turn_booking_preserves_details():
    state = ConversationState(
        intent="book_slot",
        pending_operation="book_slot",
        entities={
            "resource_id": "BC1",
            "booking_date": "2026-09-16",
            "start_time": "18:00",
            "duration_minutes": 60
        },
        missing_fields=["customer_phone"]
    )

    plan = plan_message(
        "9876543210",
        state=state,
        today=date(2026, 9, 15)
    )

    assert plan["status"] == "ready"
    assert plan["entities"]["resource_id"] == "BC1"
    assert plan["entities"]["booking_date"] == "2026-09-16"
    assert plan["entities"]["start_time"] == "18:00"
    assert plan["entities"]["duration_minutes"] == 60


def test_phone_number_follow_up_keeps_the_pending_booking_context():
    state = ConversationState(
        intent="book_slot",
        pending_operation="book_slot",
        entities={
            "resource_id": "FT1",
            "resource_type": "football",
            "booking_date": "2026-09-19",
        },
        missing_fields=["customer_phone", "start_time", "duration_minutes"],
    )

    plan = plan_message("My mobile number is 9876543210.", state=state)

    assert plan["intent"] == "book_slot"
    assert plan["entities"]["customer_phone"] == "9876543210"
    assert plan["missing_fields"] == ["start_time", "duration_minutes"]


def test_single_football_turf_is_selected_from_natural_language():
    plan = plan_message("I want to book a football court for 19.09.2026.")

    assert plan["intent"] == "book_slot"
    assert plan["entities"]["resource_type"] == "football"
    assert plan["entities"]["resource_id"] == "FT1"
    assert "resource_id" not in plan["missing_fields"]


def test_availability_question_keeps_booking_details_already_provided():
    state = ConversationState(
        intent="book_slot",
        pending_operation="book_slot",
        entities={
            "resource_id": "MR1",
            "resource_type": "indoor",
            "booking_date": "2026-09-19",
            "duration_minutes": 180,
        },
        missing_fields=["customer_phone", "start_time"],
    )

    plan = plan_message(
        "Can you tell me which time slots are available?", state=state
    )

    assert plan["intent"] == "availability"
    assert plan["entities"]["resource_id"] == "MR1"
    assert plan["entities"]["booking_date"] == "2026-09-19"
    assert plan["entities"]["duration_minutes"] == 180
    assert plan["missing_fields"] == ["start_time"]


def test_aa_session_isolation():
    store = SessionStore()
    store.get("one").entities["booking_id"] = "BKG1"

    assert "booking_id" not in store.snapshot("two").entities


def test_aa_reset_removes_only_selected_context():
    store = SessionStore()
    store.get("one").pending_operation = "cancel_booking"
    store.get("two").pending_operation = "book_slot"

    store.clear("one")

    assert store.snapshot("one").pending_operation is None
    assert store.snapshot("two").pending_operation == "book_slot"


def test_idle_session_is_replaced():
    store = SessionStore()
    state = store.get("idle")
    state.entities["booking_id"] = "BKG1"
    state.last_accessed = datetime.now(timezone.utc) - timedelta(hours=2)

    assert store.get("idle").entities == {}


def test_same_date_availability_follow_up_preserves_booking_context():
    first = plan_message(
        "Book BC1 on 2026-09-17 at 6:00 PM for 1 hour."
    )
    state = ConversationState(
        intent=first["intent"],
        entities=first["entities"],
        pending_operation=first["intent"],
        missing_fields=first["missing_fields"]
    )

    follow_up = plan_message(
        "Is BC1 available at 7:00 PM for 1 hour on the same date?",
        state=state
    )

    assert follow_up["intent"] == "availability"
    assert follow_up["status"] == "ready"
    assert follow_up["entities"]["resource_id"] == "BC1"
    assert follow_up["entities"]["booking_date"] == "2026-09-17"
    assert follow_up["entities"]["start_time"] == "19:00"
    assert follow_up["entities"]["duration_minutes"] == 60


def test_related_booking_follow_ups_preserve_customer_and_correct_one_field():
    state = ConversationState(
        intent="book_slot",
        pending_operation="book_slot",
        entities={
            "resource_id": "BC1",
            "booking_date": "2026-09-17",
            "start_time": "18:00",
            "duration_minutes": 60,
            "customer_phone": "9871234560",
            "customer_name": "Karan Malhotra"
        }
    )

    corrected_time = plan_message(
        "Actually, make it 7:00 PM for the same customer.",
        state=state
    )
    corrected_date = plan_message(
        "Actually, make it 2026-09-18 for the same customer.",
        state=state
    )
    corrected_duration = plan_message(
        "Actually, make it 90 minutes for the same customer.",
        state=state
    )

    for plan in (corrected_time, corrected_date, corrected_duration):
        assert plan["entities"]["resource_id"] == "BC1"
        assert plan["entities"]["customer_phone"] == "9871234560"
        assert plan["entities"]["customer_name"] == "Karan Malhotra"

    assert corrected_time["entities"]["start_time"] == "19:00"
    assert corrected_date["entities"]["booking_date"] == "2026-09-18"
    assert corrected_duration["entities"]["duration_minutes"] == 90
