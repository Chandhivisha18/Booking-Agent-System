from backend.agent.agent import get_tool_definitions
from backend.agent.tools import TOOL_FUNCTIONS
import pytest


EXPECTED_TOOLS = {
    "check_availability",
    "calculate_price",
    "book_slot",
    "get_booking_status",
    "cancel_booking",
    "reschedule_booking",
    "get_customer_bookings",
    "check_membership",
    "rent_equipment",
    "add_to_waitlist",
    "get_waitlist_status",
    "allocate_waitlist",
    "search_knowledge_base"
}


def test_x_registered_tools_cover_required_operations():
    assert set(TOOL_FUNCTIONS) == EXPECTED_TOOLS


def test_x_tool_definitions_match_registry():
    definitions = get_tool_definitions()
    actual = {
        definition["function"]["name"]
        for definition in definitions
    }

    assert actual == EXPECTED_TOOLS


@pytest.mark.parametrize(
    "user_request,expected_tool",
    [
        ("Is BC1 free tomorrow?", "check_availability"),
        ("How much will BC1 cost?", "calculate_price"),
        ("Book BC1 tomorrow at 5 PM for one hour.", "book_slot"),
        ("Check BKG1001.", "get_booking_status"),
        ("Cancel BKG1001.", "cancel_booking"),
        ("Move BKG1001 to 4 PM.", "reschedule_booking"),
        ("Show my bookings.", "get_customer_bookings"),
        ("What is the cancellation policy?", "search_knowledge_base")
    ]
)
@pytest.mark.xfail(
    reason=(
        "NOT IMPLEMENTED: the project delegates tool selection to live "
        "Ollama and has no deterministic planner or recorded actual-call "
        "test harness."
    ),
    strict=True
)
def test_x_actual_tool_selection(user_request, expected_tool):
    pytest.fail(
        f"No deterministic actual tool call available for {user_request}: "
        f"expected {expected_tool}."
    )
