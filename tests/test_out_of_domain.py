from backend.agent.agent import (
    OUT_OF_DOMAIN_RESPONSE,
    format_informational_answers,
    run_agent,
)
from backend.agent.session import session_store


def test_greeting_is_warm_and_does_not_force_a_booking_question():
    session_id = "friendly-greeting-test"
    session_store.clear(session_id)

    response = run_agent("Good morning!", session_id=session_id)

    assert "good" in response.lower() or "great" in response.lower()
    assert "how can i help you with your turf booking today" not in response.lower()


def test_greeting_with_a_booking_request_still_uses_normal_language_planning():
    session_id = "greeting-with-booking-test"
    session_store.clear(session_id)

    response = run_agent(
        "Hi, I need a tennis court tomorrow at 6 PM for an hour.",
        session_id=session_id,
    )

    assert "registered customer phone number" in response


def test_name_introduction_is_acknowledged_without_knowledge_base_lookup():
    session_id = "friendly-name-test"
    session_store.clear(session_id)

    response = run_agent("My name is Arjun", session_id=session_id)

    assert response == "Nice to meet you, Arjun! I’m here whenever you need me."


def test_generic_equipment_question_has_a_short_customer_facing_answer():
    response = format_informational_answers(["Can I rent equipment?"])

    assert "Absolutely" in response
    assert "equipment_rental.txt" not in response


def test_tennis_ball_price_is_explained_in_plain_language():
    response = format_informational_answers(["I need 3 tennis balls. How much?"])

    assert "3 balls" in response
    assert "₹150" in response


def test_equipment_reference_can_be_booked_in_a_follow_up():
    session_id = "equipment-reference-test"
    session_store.clear(session_id)

    run_agent("I need 3 tennis balls. How much?", session_id=session_id)
    response = run_agent("Can you book it for me?", session_id=session_id)

    assert response == (
        "Sure — I can add that equipment to your confirmed booking. "
        "Please share the booking ID."
    )


def test_out_of_domain_request_uses_deterministic_fallback():
    response = run_agent(
        "Who won the 2018 FIFA World Cup?",
        session_id="out-of-domain-test"
    )

    assert response == OUT_OF_DOMAIN_RESPONSE
    assert "turf availability" in response
