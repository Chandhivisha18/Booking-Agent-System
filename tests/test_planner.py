from datetime import date

from backend.agent.planner import (
    missing_information_response,
    plan_message,
    planner_tool_arguments
)
from backend.agent.session import ConversationState, SessionStore


def test_planner_selects_availability_without_inventing_fields():
    plan = plan_message(
        "Is BC1 free tomorrow?",
        today=date(2026, 9, 15)
    )

    assert plan["intent"] == "availability"
    assert plan["tool"] == "check_availability"
    assert plan["entities"]["resource_id"] == "BC1"
    assert "start_time" in plan["missing_fields"]
    assert "duration_minutes" in plan["missing_fields"]
    assert plan["status"] == "missing_information"


def test_planner_extracts_complete_booking_except_phone():
    plan = plan_message(
        "Book BC1 tomorrow at 5 PM for one hour.",
        today=date(2026, 9, 15)
    )

    assert plan["intent"] == "book_slot"
    assert plan["tool"] == "book_slot"
    assert plan["entities"] == {
        "resource_id": "BC1",
        "booking_date": "2026-09-16",
        "start_time": "17:00",
        "duration_minutes": 60
    }
    assert plan["missing_fields"] == ["customer_phone"]
    assert "registered customer phone number" in (
        missing_information_response(plan)
    )


def test_planner_extracts_numbered_badminton_court_booking():
    plan = plan_message(
        "book the badminton court 1 at 2.00pm tomorrow for 9871234560 "
        "and name karan malhotra for 3 hour",
        today=date(2026, 9, 17)
    )

    assert plan["status"] == "ready"
    assert plan["entities"]["resource_id"] == "BC1"
    assert plan["entities"]["booking_date"] == "2026-09-18"
    assert plan["entities"]["start_time"] == "14:00"
    assert plan["entities"]["duration_minutes"] == 180
    assert plan["entities"]["customer_phone"] == "9871234560"


def test_common_badminton_typo_still_selects_the_requested_court():
    plan = plan_message(
        "Book a badmintton court 1 for my number 9876543210 for 2 hours "
        "at 3 PM on 20.09.2026."
    )

    assert plan["status"] == "ready"
    assert plan["entities"]["resource_id"] == "BC1"
    assert plan["entities"]["resource_type"] == "badminton"


def test_spaced_resource_id_and_natural_time_and_duration_are_normalized():
    plan = plan_message(
        "Can you please arrange BC 1 this Sunday at 7 in the evening "
        "for one and a half hours?",
        today=date(2026, 9, 15),
    )

    assert plan["intent"] == "book_slot"
    assert plan["entities"]["resource_id"] == "BC1"
    assert plan["entities"]["booking_date"] == "2026-09-20"
    assert plan["entities"]["start_time"] == "19:00"
    assert plan["entities"]["duration_minutes"] == 90


def test_noon_is_normalized_to_an_exact_time():
    plan = plan_message("I need a badminton court tomorrow at noon for an hour.")

    assert plan["entities"]["start_time"] == "12:00"


def test_explicit_non_member_claim_is_not_forwarded_as_member():
    plan = plan_message(
        "I am not a member. Book BC1 tomorrow at 10 AM for one hour "
        "for 9871234560.",
        today=date(2026, 9, 17)
    )

    assert "membership_claim" not in plan["entities"]


def test_planner_never_guesses_cancel_id():
    plan = plan_message("Cancel my booking.")

    assert plan["intent"] == "cancel_booking"
    assert plan["tool"] == "cancel_booking"
    assert plan["missing_fields"] == ["booking_id"]
    assert planner_tool_arguments(plan)["booking_id"] is None


def test_planner_detects_reschedule_without_booking_word():
    plan = plan_message(
        "reschedule the tennis court 1 at 2.00 pm 18.09.2026 "
        "for 9871234560and name karan malhotra for 1 hour"
    )

    assert plan["intent"] == "reschedule_booking"
    assert plan["entities"]["new_date"] == "2026-09-18"
    assert plan["entities"]["new_start_time"] == "14:00"
    assert plan["entities"]["customer_phone"] == "9871234560"


def test_planner_treats_resource_information_as_informational():
    plan = plan_message("I want information about the available resources")

    assert plan["intent"] == "informational"
    assert plan["missing_fields"] == []


def test_equipment_booking_is_not_mistaken_for_a_facility_booking():
    plan = plan_message("Book 2 equipment items for me")

    assert plan["intent"] == "rent_equipment"
    assert plan["tool"] == "rent_equipment"


def test_tennis_ball_price_uses_singular_natural_language():
    plan = plan_message("I need 3 tennis ball. How much?")

    assert plan["intent"] == "informational"


def test_detail_rich_tennis_ball_rental_is_not_mistaken_for_opening_hours():
    plan = plan_message(
        "My number is 9876543210. I need a can of tennis balls tomorrow "
        "for 2 hours at 3 PM."
    )

    assert plan["intent"] == "rent_equipment"
    assert plan["entities"]["equipment_id"] == "EQ-TB"
    assert plan["entities"]["quantity"] == 1
    assert plan["entities"]["customer_phone"] == "9876543210"
    assert plan["missing_fields"] == ["booking_id"]


def test_how_to_book_is_informational():
    plan = plan_message("how to book")

    assert plan["intent"] == "informational"
    assert plan["missing_fields"] == []


def test_booking_request_when_available_is_availability():
    plan = plan_message(
        "I want to book BC2 today when it is available",
        today=date(2026, 9, 17)
    )

    assert plan["intent"] == "availability"
    assert plan["entities"]["resource_id"] == "BC2"
    assert plan["entities"]["booking_date"] == "2026-09-17"


def test_unsupported_cricket_booking_is_out_of_domain():
    plan = plan_message("I want to book a cricket club")

    assert plan["status"] == "out_of_domain"


def test_planner_detects_out_of_domain_without_tool():
    plan = plan_message("Who won the 2018 FIFA World Cup?")

    assert plan["status"] == "out_of_domain"
    assert plan["tool"] is None


def test_session_store_isolates_sessions():
    store = SessionStore()
    first = store.get("first")
    second = store.get("second")

    first.entities["resource_id"] = "BC1"
    first.pending_operation = "book_slot"

    assert second.entities == {}
    assert second.pending_operation is None

    store.clear("first")
    assert store.get("first").entities == {}


def test_planner_merges_follow_up_state():
    state = ConversationState(
        intent="book_slot",
        entities={
            "resource_id": "BC1",
            "booking_date": "2026-09-16",
            "start_time": "17:00",
            "duration_minutes": 60
        },
        pending_operation="book_slot",
        missing_fields=["customer_phone"]
    )

    plan = plan_message(
        "9876543210",
        state=state,
        today=date(2026, 9, 15)
    )

    assert plan["status"] == "ready"
    assert plan["entities"]["customer_phone"] == "9876543210"


def test_full_tennis_booking_message_is_normalized():
    plan = plan_message(
        "ph num - 9600911304, name Karan Kumar, "
        "Tennis Court on 04.10.2026 at 10.00 AM for 2 hrs",
        today=date(2026, 9, 15)
    )

    assert plan["intent"] == "book_slot"
    assert plan["status"] == "ready"
    assert plan["missing_fields"] == []
    assert plan["entities"]["resource_id"] == "TC1"
    assert plan["entities"]["resource_type"] == "tennis"
    assert plan["entities"]["booking_date"] == "2026-10-04"
    assert plan["entities"]["start_time"] == "10:00"
    assert plan["entities"]["duration_minutes"] == 120
    assert plan["entities"]["customer_phone"] == "9600911304"
    assert plan["entities"]["customer_name"] == "Karan Kumar"


def test_parser_normalizes_individual_formats():
    plan = plan_message(
        "Book tennis court on 04.10.2026 at 10.00 AM for 2 hrs.",
        today=date(2026, 9, 15)
    )

    assert plan["entities"]["booking_date"] == "2026-10-04"
    assert plan["entities"]["start_time"] == "10:00"
    assert plan["entities"]["duration_minutes"] == 120


def test_later_message_clears_only_corrected_value():
    state = ConversationState(
        intent="book_slot",
        pending_operation="book_slot",
        entities={
            "resource_id": "TC1",
            "booking_date": "2026-10-04",
            "start_time": "10:00",
            "duration_minutes": 120,
            "customer_phone": "9600911304"
        },
        missing_fields=[]
    )

    plan = plan_message(
        "Actually, make it 11.00 AM.",
        state=state,
        today=date(2026, 9, 15)
    )

    assert plan["entities"]["start_time"] == "11:00"
    assert plan["entities"]["resource_id"] == "TC1"
    assert plan["entities"]["customer_phone"] == "9600911304"
