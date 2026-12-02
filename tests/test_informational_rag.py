import pytest

from backend.agent.agent import run_agent
from backend.agent.planner import plan_message


def fake_chunks(question, top_k):
    if "waitlist" in question.lower():
        return []

    source = "membership.txt" if "membership" in question.lower() else (
        "equipment_rental.txt"
        if "equipment" in question.lower()
        else "cancellation_policy.txt"
    )

    return [{
        "text": f"Approved answer for: {question}",
        "metadata": {"document_name": source},
        "distance": 0.1
    }]


def test_informational_membership_question_has_no_booking_fields():
    plan = plan_message("Does membership discount apply to equipment rental?")

    assert plan["intent"] == "informational"
    assert plan["missing_fields"] == []
    assert plan["tool"] == "search_knowledge_base"


def test_membership_equipment_question_is_informational_even_when_rental_is_present():
    plan = plan_message("If I am a member, will my membership discount apply to equipment rental?")

    assert plan["intent"] == "informational"
    assert plan["tool"] == "search_knowledge_base"
    assert plan["missing_fields"] == []


def test_multiple_informational_questions_are_split_and_labelled(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        fake_chunks
    )

    response = run_agent(
        "What is the cancellation policy? "
        "How much does football equipment cost? "
        "What is the waitlist policy?",
        session_id="informational-test"
    )

    assert "cancellation_policy.txt" not in response
    assert "equipment_rental.txt" not in response
    assert (
        "Waitlist policy information is currently unavailable because no "
        "approved waitlist policy is present in the knowledge base."
        in response
    )
    assert response.count("Approved answer") == 2


def source_aware_chunks(question, top_k):
    lowered = question.lower()
    source = (
        "membership.txt"
        if "membership" in lowered
        else "equipment_rental.txt"
        if "equipment" in lowered
        else "opening_hours.txt"
    )
    return [{
        "text": f"Approved answer for: {question}",
        "metadata": {
            "document_name": source,
            "section": "Approved section"
        },
        "distance": 0.1
    }]


@pytest.mark.parametrize("question", [
    "If I am a member, will my membership discount apply to equipment rental?",
    "Does membership discount apply to equipment?",
    "Do members get discounts on football rental?",
    "Is equipment rental included in membership benefits?",
])
def test_membership_discount_for_equipment_uses_approved_answer(
    monkeypatch,
    question
):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        source_aware_chunks
    )

    response = run_agent(question, session_id=f"discount-{question[:8]}")

    assert response == (
        "No. Membership discounts apply to facility bookings only.\n"
        "Equipment rental charges are separate and are not eligible for the "
        "membership discount."
    )


def test_required_multi_topic_informational_response(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        source_aware_chunks
    )

    response = run_agent(
        "What are the opening hours, football equipment charges, membership "
        "benefits, and waitlist policy?",
        session_id="multi-topic-required"
    )

    assert response.count("Approved answer") == 3
    assert ".txt" not in response
    assert (
        "Waitlist policy information is currently unavailable because no "
        "approved waitlist policy is present in the knowledge base."
        in response
    )
    assert "Please provide" not in response


def test_short_multi_topic_informational_request_is_not_waitlist_registration(
    monkeypatch
):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        source_aware_chunks
    )

    response = run_agent(
        "Tell me about opening hours, membership benefits, equipment pricing, "
        "and waitlists.",
        session_id="multi-topic-short"
    )

    assert "Please provide" not in response
    assert response.count("Approved answer") == 2
    assert ".txt" not in response
    assert "Waitlist policy information is currently unavailable" in response


def test_informational_request_never_dispatches_booking(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        fake_chunks
    )

    def fail_dispatch(*args, **kwargs):
        raise AssertionError("booking/tool dispatch must not occur")

    monkeypatch.setattr("backend.agent.agent.dispatch_tool", fail_dispatch)

    response = run_agent(
        "What are the opening hours?",
        session_id="informational-no-dispatch"
    )

    assert "Knowledge base" not in response
    assert "opening_hours.txt" not in response
    assert "Approved answer" in response or "could not find" in response


def test_waitlist_question_is_safe_when_source_is_empty(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        lambda question, top_k: (_ for _ in ()).throw(
            AssertionError("empty waitlist source should not be retrieved")
        )
    )

    response = run_agent(
        "What is the waitlist policy?",
        session_id="empty-waitlist-test"
    )

    assert "unavailable" in response.lower()
    assert "policy" in response.lower()


def test_how_to_book_returns_requirements_without_missing_fields():
    response = run_agent("how to book", session_id="how-to-book")

    assert "registered phone number" in response
    assert "Please provide" not in response


def test_facility_and_timing_questions_use_opening_hours_source(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        source_aware_chunks
    )

    badminton = run_agent(
        "is there badminton ground",
        session_id="badminton-question"
    )
    timing = run_agent(
        "what is the opn timing",
        session_id="opening-timing-question"
    )

    assert "Approved answer" in badminton
    assert "Approved answer" in timing
    assert ".txt" not in badminton
    assert ".txt" not in timing


def test_cricket_question_is_answered_as_unsupported():
    response = run_agent(
        "is there cricket ground",
        session_id="cricket-question"
    )

    assert "do not currently offer a cricket ground" in response.lower()


def test_opening_hours_fallback_handles_typo_without_retrieval(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.agent.search_knowledge_base",
        lambda question, top_k: []
    )

    response = run_agent(
        "what is the opn timing",
        session_id="opening-typo-fallback"
    )

    assert "opening_hours.txt" not in response
    assert "6:00 AM" in response
