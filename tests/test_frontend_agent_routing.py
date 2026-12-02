from datetime import date

import pytest

from backend.agent.agent import run_agent
from backend.agent.planner import parse_relative_date, plan_message
from backend.agent.session import session_store
from backend.agent.tools import availability_tool, booking_tool


TODAY = date(2026, 9, 16)


def test_repeated_badminton_requests_keep_badminton_context(monkeypatch):
    calls = []

    def capture_dispatch(tool_name, arguments):
        calls.append((tool_name, arguments.copy()))
        return {
            "success": True,
            "available": True,
            "booking_date": arguments["booking_date"],
            "start_time": arguments["start_time"],
            "duration_minutes": arguments["duration_minutes"],
            "resource_type": arguments["resource_type"],
            "resource_id": None,
            "resources": [{"resource_id": "BC1", "name": "Badminton Court 1"}]
        }

    monkeypatch.setattr("backend.agent.agent.dispatch_tool", capture_dispatch)
    session_id = "repeated-badminton-routing"
    session_store.clear(session_id)
    prompt = "Is badminton available tomorrow at 6:00 PM for 60 minutes?"

    run_agent(prompt, session_id=session_id)
    run_agent(prompt, session_id=session_id)

    assert len(calls) == 2
    assert all(call[1]["resource_type"] == "badminton" for call in calls)
    assert all(call[1]["resource_id"] is None for call in calls)


def test_switching_from_badminton_to_football_does_not_leak_context(monkeypatch):
    calls = []

    def capture_dispatch(tool_name, arguments):
        calls.append(arguments.copy())
        return {
            "success": True,
            "available": True,
            "booking_date": arguments["booking_date"],
            "start_time": arguments["start_time"],
            "duration_minutes": arguments["duration_minutes"],
            "resource_type": arguments["resource_type"],
            "resources": [{"resource_id": "FT1", "name": "Football Turf A"}]
        }

    monkeypatch.setattr("backend.agent.agent.dispatch_tool", capture_dispatch)
    session_id = "resource-switch-routing"
    session_store.clear(session_id)

    run_agent(
        "Is badminton available tomorrow at 6:00 PM for 60 minutes?",
        session_id=session_id
    )
    run_agent(
        "Is football available tomorrow at 6:00 PM for 60 minutes?",
        session_id=session_id
    )

    assert calls[0]["resource_type"] == "badminton"
    assert calls[1]["resource_type"] == "football"
    assert calls[1]["resource_id"] is None


def test_invalid_resource_id_is_rejected_without_fallback():
    plan = plan_message(
        "Book FC1 tomorrow at 3:00 PM for 1 hour.",
        today=TODAY
    )
    result = booking_tool({
        **plan["entities"],
        "customer_phone": "9871234560",
        "is_member": False
    })

    assert plan["entities"]["resource_id"] == "FC1"
    assert result["success"] is False
    assert "Resource FC1 does not exist" in result["error"]
    assert "resource_id" not in result


@pytest.mark.parametrize("prompt", [
    "I am a member. Book BC1 tomorrow at 10:00 AM for 1 hour. "
    "My phone number is 9871234560 and my name is Karan Malhotra.",
    "I am a member. Book BC1 7 days from today at 10:00 AM for 1 hour. "
    "My phone number is 9871234560 and my name is Karan Malhotra.",
    "I am a member. Book BC1 8 days from today at 10:00 AM for 1 hour. "
    "My phone number is 9871234560 and my name is Karan Malhotra.",
])
def test_member_booking_phrasing_is_booking_intent(prompt):
    plan = plan_message(prompt, today=TODAY)

    assert plan["intent"] == "book_slot"
    assert plan["tool"] == "book_slot"
    assert plan["tool"] != "search_knowledge_base"
    assert plan["entities"]["customer_phone"] == "9871234560"
    assert plan["entities"]["customer_name"] == "Karan Malhotra"


def test_membership_benefits_question_remains_informational():
    plan = plan_message(
        "I am a member. What are my membership benefits?",
        today=TODAY
    )

    assert plan["intent"] == "informational"
    assert plan["tool"] == "search_knowledge_base"
    assert plan["missing_fields"] == []


def test_relative_date_arithmetic_is_deterministic():
    assert parse_relative_date("today", TODAY) == date(2026, 9, 16)
    assert parse_relative_date("tomorrow", TODAY) == date(2026, 9, 17)
    assert parse_relative_date("day after tomorrow", TODAY) == date(2026, 9, 18)
    assert parse_relative_date("3 days from today", TODAY) == date(2026, 9, 19)
    assert parse_relative_date("exactly 4 days from today", TODAY) == date(2026, 9, 20)

    three_days = plan_message(
        "Book BC1 3 days from today at 10 AM for 1 hour.",
        today=TODAY
    )
    four_days = plan_message(
        "Book BC1 4 days from today at 10 AM for 1 hour.",
        today=TODAY
    )

    assert three_days["entities"]["booking_date"] == "2026-09-19"
    assert four_days["entities"]["booking_date"] == "2026-09-20"
    assert three_days["entities"]["booking_date"] != four_days["entities"]["booking_date"]


def test_broad_information_request_has_no_booking_fields():
    plan = plan_message(
        "Tell me about opening hours, membership benefits, equipment pricing, "
        "cancellation policy, and waitlists.",
        today=TODAY
    )

    assert plan["intent"] == "informational"
    assert plan["tool"] == "search_knowledge_base"
    assert plan["missing_fields"] == []


def test_resource_specific_minimum_duration_validation():
    football = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "18:00",
        "duration_minutes": 30,
        "resource_type": "football"
    })
    multipurpose = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "10:00",
        "duration_minutes": 60,
        "resource_id": "MR1",
        "resource_type": "indoor"
    })
    badminton = availability_tool({
        "booking_date": "2026-09-17",
        "start_time": "18:00",
        "duration_minutes": 60,
        "resource_type": "badminton"
    })

    assert football["success"] is False
    assert "Football Turf A" in football["error"]
    assert multipurpose["success"] is False
    assert "Multipurpose Room" in multipurpose["error"]
    assert badminton["success"] is True
    assert "Multipurpose Room" not in badminton.get("error", "")
