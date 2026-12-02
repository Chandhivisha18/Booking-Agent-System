import json
import logging
import re
from pathlib import Path

from backend.agent.ollama_client import chat
from backend.agent.prompts import SYSTEM_PROMPT
from backend.agent.tool_dispatcher import dispatch_tool
from backend.agent.tools import TOOL_FUNCTIONS
from backend.agent.planner import (
    missing_information_response,
    plan_message,
    planner_tool_arguments,
)
from backend.agent.session import session_store
from backend.rag.retriever import search_knowledge_base
from backend.database.models import Resource


logger = logging.getLogger(__name__)


# ============================================================
# Build Ollama Tool Definitions
# ============================================================

def get_tool_definitions():
    tools = []

    for tool_name, tool_function in TOOL_FUNCTIONS.items():
        input_model = tool_function.input_model
        schema = input_model.model_json_schema()

        tool_definition = {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": tool_function.description,
                "parameters": schema,
            },
        }

        tools.append(tool_definition)

    return tools


# ============================================================
# Membership Detection
# ============================================================

def detect_membership(user_message):
    text = user_message.lower()

    # --------------------------------------------------------
    # Explicitly non-member
    # --------------------------------------------------------

    non_member_keywords = [
        "non-member",
        "non member",
        "not a member",
        "not member",
        "without membership",
        "no membership",
    ]

    for keyword in non_member_keywords:
        if keyword in text:
            return False

    # --------------------------------------------------------
    # Explicitly member
    # --------------------------------------------------------

    member_keywords = [
        "i am a member",
        "i'm a member",
        "active member",
        "my membership",
        "with membership",
    ]

    for keyword in member_keywords:
        if keyword in text:
            return True

    # --------------------------------------------------------
    # Default
    # --------------------------------------------------------

    return False


# ============================================================
# Get Resource Name
# ============================================================

def get_resource_name(resource_id):
    resource = Resource.get_or_none(
        Resource.resource_id == resource_id
    )

    if resource:
        return resource.name

    return resource_id


# ============================================================
# Normalize Tool Arguments
# ============================================================

def normalize_tool_arguments(
    tool_name,
    arguments,
    user_message,
):
    # --------------------------------------------------------
    # Ollama can sometimes return arguments as JSON string
    # --------------------------------------------------------

    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return arguments

    # --------------------------------------------------------
    # Make a copy so original arguments are not modified
    # --------------------------------------------------------

    if isinstance(arguments, dict):
        arguments = arguments.copy()
    else:
        return arguments

    # --------------------------------------------------------
    # Membership must come from the user's actual message
    # --------------------------------------------------------

    membership_tools = [
        "calculate_price",
        "book_slot",
        "reschedule_booking",
    ]

    if tool_name in membership_tools:
        arguments["is_member"] = detect_membership(
            user_message
        )

    return arguments


# ============================================================
# Format Booking Confirmation
# ============================================================

def format_booking_confirmation(result):
    booking_id = result.get(
        "booking_id",
        "N/A",
    )

    resource_id = result.get(
        "resource_id"
    )

    resource_name = result.get(
        "resource_name"
    )

    # --------------------------------------------------------
    # Get actual resource name from database
    # --------------------------------------------------------

    if not resource_name and resource_id:
        resource_name = get_resource_name(
            resource_id
        )

    booking_date = result.get(
        "booking_date",
        "N/A",
    )

    start_time = result.get(
        "start_time",
        "N/A",
    )

    end_time = result.get(
        "end_time",
        "N/A",
    )

    total_price = result.get(
        "total_price",
        0,
    )

    return f"""BOOKING CONFIRMED

Booking ID: {booking_id}

Resource: {resource_name}

Date: {booking_date}

Time: {start_time} - {end_time}

Status: Confirmed

Total Price: ₹{float(total_price):.2f}"""


# ============================================================
# Format Reschedule Confirmation
# ============================================================

def format_reschedule_confirmation(result):
    booking_id = result.get(
        "booking_id",
        "N/A",
    )

    resource_id = result.get(
        "resource_id"
    )

    resource_name = result.get(
        "resource_name"
    )

    # --------------------------------------------------------
    # Get actual resource name from database
    # --------------------------------------------------------

    if not resource_name and resource_id:
        resource_name = get_resource_name(
            resource_id
        )

    # --------------------------------------------------------
    # Reschedule tool may return new_* fields
    # --------------------------------------------------------

    new_date = result.get(
        "new_booking_date",
        result.get(
            "booking_date",
            "N/A",
        ),
    )

    new_start_time = result.get(
        "new_start_time",
        result.get(
            "start_time",
            "N/A",
        ),
    )

    new_end_time = result.get(
        "new_end_time",
        result.get(
            "end_time",
            "N/A",
        ),
    )

    total_price = result.get(
        "total_price",
        0,
    )

    return f"""BOOKING RESCHEDULED

Booking ID: {booking_id}

Resource: {resource_name}

New Date: {new_date}

New Time: {new_start_time} - {new_end_time}

Status: Confirmed

Total Price: ₹{float(total_price):.2f}"""


# ============================================================
# Format Cancellation
# ============================================================

def format_cancellation_response(result):
    booking_id = result.get(
        "booking_id",
        "N/A",
    )

    return f"""BOOKING CANCELLED

Booking ID: {booking_id}

Status: Cancelled"""


# ============================================================
# Format Customer Booking History
# ============================================================

def format_customer_bookings(result):
    customer_name = result.get(
        "customer_name",
        "Customer",
    )

    bookings = result.get(
        "bookings",
        [],
    )

    # --------------------------------------------------------
    # No bookings
    # --------------------------------------------------------

    if not bookings:
        return f"No bookings found for {customer_name}."

    # --------------------------------------------------------
    # Start response
    # --------------------------------------------------------

    response = (
        f"BOOKING HISTORY\n\n"
        f"Customer: {customer_name}\n\n"
    )

    # --------------------------------------------------------
    # Format every booking
    # --------------------------------------------------------

    for booking in bookings:
        booking_id = booking.get(
            "booking_id",
            "N/A",
        )

        resource_id = booking.get(
            "resource_id"
        )

        # ----------------------------------------------------
        # Always get actual resource name from database
        # ----------------------------------------------------

        resource_name = (
            get_resource_name(resource_id)
            if resource_id
            else "N/A"
        )

        booking_date = booking.get(
            "booking_date",
            "N/A",
        )

        start_time = booking.get(
            "start_time",
            "N/A",
        )

        end_time = booking.get(
            "end_time",
            "N/A",
        )

        total_price = booking.get(
            "total_price",
            0,
        )

        status = booking.get(
            "status",
            "N/A",
        )

        response += f"""BOOKING STATUS

Booking ID: {booking_id}

Status: {status.capitalize()}

Resource: {resource_name}

Date: {booking_date}

Time: {start_time} - {end_time}

Total Price: ₹{float(total_price):.2f}

"""

    return response.strip()


# ============================================================
# Format Availability Response
# ============================================================

def format_availability_response(result):
    """
    Create a deterministic human-readable response for
    availability results.

    The response is intentionally NOT sent back to Ollama.

    Underlying availability function:

        []      -> no resource available
        [dict]  -> one or more resources available
    """

    # ========================================================
    # Tool Failure
    # ========================================================

    if result.get("success") is False:
        error_message = result.get(
            "error",
            "Unable to check availability.",
        )

        return (
            f"Unable to check availability. "
            f"Reason: {error_message}"
        )

    # ========================================================
    # Request Details
    # ========================================================

    booking_date = result.get(
        "booking_date",
        "N/A",
    )

    start_time = result.get(
        "start_time",
        "N/A",
    )

    duration_minutes = result.get(
        "duration_minutes",
        "N/A",
    )

    # ========================================================
    # Resource Results
    # ========================================================

    resources = result.get(
        "resources",
        [],
    )

    # ========================================================
    # NO AVAILABLE RESOURCE
    # ========================================================

    if not resources:
        resource_id = result.get(
            "resource_id"
        )

        resource_type = result.get(
            "resource_type"
        )

        # ----------------------------------------------------
        # If a specific resource was requested,
        # get its actual database name.
        # ----------------------------------------------------

        if resource_id:
            resource_description = get_resource_name(
                resource_id
            )
        elif resource_type:
            resource_description = (
                f"{resource_type} resources"
            )
        else:
            resource_description = (
                "The requested resource"
            )

        return (
            f"{resource_description} is not available "
            f"on {booking_date} at {start_time} "
            f"for {duration_minutes} minutes."
        )

    # ========================================================
    # ONE OR MORE AVAILABLE RESOURCES
    # ========================================================

    response_lines = [
        (
            f"Available resources on "
            f"{booking_date} at {start_time} "
            f"for {duration_minutes} minutes:"
        )
    ]

    # ========================================================
    # Format Each Available Resource
    # ========================================================

    for resource in resources:
        resource_id = resource.get(
            "resource_id",
            "N/A",
        )

        resource_name = resource.get(
            "name",
            resource_id,
        )

        hourly_rate = resource.get(
            "hourly_rate"
        )

        if hourly_rate is not None:
            response_lines.append(
                f"- {resource_name} "
                f"({resource_id}) — "
                f"₹{float(hourly_rate):.2f}/hour"
            )
        else:
            response_lines.append(
                f"- {resource_name} "
                f"({resource_id})"
            )

    return "\n".join(response_lines)


# ============================================================
# Handle Deterministic Results
# ============================================================

def handle_deterministic_result(
    tool_name,
    tool_result,
):
    # ========================================================
    # Make sure result is a dictionary
    # ========================================================

    if not isinstance(tool_result, dict):
        return None

    # ========================================================
    # Availability
    # ========================================================

    if tool_name == "check_availability":
        return format_availability_response(
            tool_result
        )

    # ========================================================
    # Tool Failure
    # ========================================================

    if tool_result.get("success") is False:
        return None

    # ========================================================
    # Booking
    # ========================================================

    if tool_name == "book_slot":
        return format_booking_confirmation(
            tool_result
        )

    # ========================================================
    # Rescheduling
    # ========================================================

    if tool_name == "reschedule_booking":
        return format_reschedule_confirmation(
            tool_result
        )

    # ========================================================
    # Cancellation
    # ========================================================

    if tool_name == "cancel_booking":
        return format_cancellation_response(
            tool_result
        )

    # ========================================================
    # Customer Booking History
    # ========================================================

    if tool_name == "get_customer_bookings":
        return format_customer_bookings(
            tool_result
        )

    # ========================================================
    # Booking Status
    # ========================================================

    if tool_name == "get_booking_status":
        if tool_result.get("success"):
            return (
                f"Booking {tool_result['booking_id']} is "
                f"{tool_result['status']}."
            )

    # ========================================================
    # Calculate Price
    # ========================================================

    if tool_name == "calculate_price":
        return (
            f"The estimated price is "
            f"₹{float(tool_result['final_price']):.2f}."
        )

    # ========================================================
    # Membership
    # ========================================================

    if tool_name == "check_membership":
        return tool_result.get(
            "message",
            "Membership information is unavailable.",
        )

    # ========================================================
    # Equipment Rental
    # ========================================================

    if tool_name == "rent_equipment":
        return tool_result.get(
            "message",
            "Equipment rental completed.",
        )

    # ========================================================
    # Waitlist Status
    # ========================================================

    if tool_name == "get_waitlist_status":
        entries = tool_result.get("entries") or []

        if not entries:
            return (
                "You do not have any active waitlist entries."
            )

        lines = ["Your waitlist entries:"]

        for entry in entries:
            lines.append(
                f"- {entry['resource_id']} "
                f"on {entry['booking_date']} "
                f"at {entry['start_time']} "
                f"({entry['status']})"
            )

        return "\n".join(lines)

    # ========================================================
    # Add To Waitlist
    # ========================================================

    if tool_name == "add_to_waitlist":
        return tool_result.get(
            "message",
            "You have been added to the waitlist.",
        )

    # ========================================================
    # Allocate Waitlist
    # ========================================================

    if tool_name == "allocate_waitlist":
        return tool_result.get(
            "message",
            "The waitlist slot has been offered. "
            "No booking was confirmed.",
        )

    # ========================================================
    # No Deterministic Response
    # ========================================================

    return None


def format_tool_failure(tool_name, tool_result):
    error = tool_result.get(
        "error",
        tool_result.get(
            "message",
            f"Unable to complete {tool_name}.",
        ),
    )

    return (
        f"Unable to complete the request. "
        f"Reason: {error}"
    )


# ============================================================
# Informational Source Mapping
# ============================================================

INFORMATIONAL_SOURCE_TOPICS = {
    "cancellation": "cancellation_policy.txt",
    "cancel": "cancellation_policy.txt",

    "equipment": "equipment_rental.txt",
    "racket": "equipment_rental.txt",
    "shuttlecock": "equipment_rental.txt",

    "membership": "membership.txt",
    "member": "membership.txt",

    # Pricing-related terms must come before facility names.
    "pricing": "pricing_and_payment.txt",
    "price": "pricing_and_payment.txt",
    "payment": "pricing_and_payment.txt",
    "cost": "pricing_and_payment.txt",

    "opening": "opening_hours.txt",
    "open timing": "opening_hours.txt",
    "opening time": "opening_hours.txt",
    "timing": "opening_hours.txt",
    "opn": "opening_hours.txt",
    "hours": "opening_hours.txt",

    # Facility names are intentionally later because a question
    # such as "How much does badminton court 1 cost?"
    # contains both "badminton" and "cost".
    "badminton": "opening_hours.txt",
    "football": "opening_hours.txt",
    "tennis": "opening_hours.txt",
    "multipurpose": "opening_hours.txt",
    "shoes": "opening_hours.txt",

    "waitlist": "waitlist_priority.txt",
    "waiting list": "waitlist_priority.txt",
}
def _expected_source_for_question(question):
    lowered = question.lower()

    # ----------------------------------------------------
    # Explicit pricing questions
    # ----------------------------------------------------
    #
    # Pricing intent must be checked before generic facility
    # names such as "badminton", "football", and "tennis".
    # Otherwise:
    #
    # "How much does badminton court 1 cost?"
    #
    # would match "badminton" first and incorrectly select
    # opening_hours.txt.
    # ----------------------------------------------------

    pricing_question = (
        re.search(
            r"\bhow\s+much\b",
            lowered,
        )
        or re.search(
            r"\b(?:price|pricing|cost|rate|charge|charges)\b",
            lowered,
        )
    )

    if pricing_question:
        # ------------------------------------------------
        # Football equipment vs football turf
        # ------------------------------------------------
        #
        # "football turf" is facility pricing.
        # "football", "football rental", or "football
        # equipment" refers to the equipment rental KB.
        # ------------------------------------------------

        if "football" in lowered:
            if any(
                term in lowered
                for term in (
                    "turf",
                    "facility",
                    "ground",
                    "field",
                )
            ):
                return "pricing_and_payment.txt"

            if any(
                term in lowered
                for term in (
                    "equipment",
                    "rental",
                    "ball",
                )
            ):
                return "equipment_rental.txt"

            # Existing project behavior treats a generic
            # football price question as equipment pricing.
            return "equipment_rental.txt"

        # ------------------------------------------------
        # Other facility pricing
        # ------------------------------------------------

        if any(
            term in lowered
            for term in (
                "badminton",
                "court",
                "tennis",
                "multipurpose",
                "room",
                "turf",
            )
        ):
            return "pricing_and_payment.txt"

    # ----------------------------------------------------
    # Existing topic mapping
    # ----------------------------------------------------

    for topic, source_name in INFORMATIONAL_SOURCE_TOPICS.items():
        if topic in lowered:
            return source_name

    return None
def _expected_sources_for_question(question):
    lowered = question.lower()

    if (
        any(
            term in lowered
            for term in ("membership", "member")
        )
        and any(
            term in lowered
            for term in (
                "equipment",
                "rental",
                "football",
            )
        )
        and any(
            term in lowered
            for term in (
                "discount",
                "benefit",
                "included",
            )
        )
    ):
        return [
            "membership.txt",
            "equipment_rental.txt",
        ]

    source = _expected_source_for_question(question)

    return [source] if source else []


# ============================================================
# Opening Hours Fallback
# ============================================================

def _opening_hours_fallback(question, knowledge_base):
    source_path = knowledge_base / "opening_hours.txt"

    if not source_path.exists():
        return None

    content = source_path.read_text(
        encoding="utf-8"
    ).strip()

    lowered = question.lower()

    section_terms = {
        "badminton": "BADMINTON COURTS",
        "tennis": "TENNIS COURT",
        "football": "FOOTBALL TURF",
        "multipurpose": "MULTIPURPOSE ROOM",
    }

    requested_section = next(
        (
            section
            for term, section in section_terms.items()
            if term in lowered
        ),
        None,
    )

    if requested_section:
        match = re.search(
            rf"SECTION:\s*{re.escape(requested_section)}.*?"
            rf"(?=\n\nSECTION:|$)",
            content,
            re.IGNORECASE | re.DOTALL,
        )

        if match:
            content = match.group(0).strip()

    # --------------------------------------------------------
    # IMPORTANT:
    # The filename is an internal implementation detail.
    # Never expose it in the customer-facing response.
    # --------------------------------------------------------

    return f"Opening hours:\n{content}"


# ============================================================
# Format Informational Answers
# ============================================================

def format_informational_answers(questions):
    answers = []

    knowledge_base = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "knowledge_base"
    )

    seen = set()

    for question in questions:
        lowered_question = question.lower()

        # ----------------------------------------------------
        # Equipment rental question
        # ----------------------------------------------------

        if re.search(
            r"\bcan\s+i\s+rent\s+equipment\b",
            lowered_question,
        ):
            answer = (
                "Absolutely. You can reserve equipment with "
                "your facility booking or rent it when you arrive, "
                "subject to availability. We offer badminton rackets "
                "and shuttlecocks, footballs, tennis rackets, "
                "and tennis-ball cans."
            )

            if answer not in seen:
                answers.append(answer)
                seen.add(answer)

            continue

        # ----------------------------------------------------
        # Generic equipment question
        # ----------------------------------------------------

        if (
            "equipment" in lowered_question
            and not any(
                item in lowered_question
                for item in (
                    "football",
                    "racket",
                    "shuttlecock",
                    "tennis ball",
                )
            )
            and not any(
                term in lowered_question
                for term in (
                    "membership",
                    "member",
                    "discount",
                    "benefit",
                    "included",
                )
            )
        ):
            answer = (
                "Sorry about that — I understand you’re asking "
                "about equipment. Tell me the item you need "
                "(for example, football, tennis balls, or a "
                "badminton racket) and the quantity, and I’ll "
                "help with the price or rental."
            )

            if answer not in seen:
                answers.append(answer)
                seen.add(answer)

            continue

        # ----------------------------------------------------
        # Tennis balls price
        # ----------------------------------------------------

        if (
            re.search(
                r"\btennis\s+balls?\b",
                lowered_question,
            )
            and re.search(
                r"\b(?:how\s+much|cost|price|charges?)\b",
                lowered_question,
            )
        ):
            answer = (
                "Tennis balls are rented by the can. "
                "One can contains 3 balls and costs "
                "₹150 per session."
            )

            if answer not in seen:
                answers.append(answer)
                seen.add(answer)

            continue

        # ----------------------------------------------------
        # Booking process question
        # ----------------------------------------------------

        if re.search(
            r"\bhow\s+(?:do\s+i|can\s+i|to)\s+"
            r"(?:book|reserve)\b"
            r"|\bbooking\s+process\b",
            lowered_question,
        ):
            answer = (
                "To make a booking, provide your registered "
                "phone number, the resource or facility, "
                "booking date, start time, and duration. "
                "I will check availability and confirm the price."
            )

            if answer not in seen:
                answers.append(answer)
                seen.add(answer)

            continue

        # ----------------------------------------------------
        # Determine expected KB source
        # ----------------------------------------------------

        expected_sources = _expected_sources_for_question(
            question
        )

        expected_source = (
            expected_sources[0]
            if expected_sources
            else None
        )

        # ----------------------------------------------------
        # Waitlist policy
        # ----------------------------------------------------

        if expected_source == "waitlist_priority.txt":
            source_path = (
                knowledge_base / expected_source
            )

            if (
                not source_path.exists()
                or not source_path.read_text(
                    encoding="utf-8"
                ).strip()
            ):
                message = (
                    "Waitlist policy information is currently "
                    "unavailable because no approved waitlist "
                    "policy is present in the knowledge base."
                )

                if message not in seen:
                    answers.append(message)
                    seen.add(message)

                continue

        # ----------------------------------------------------
        # Retrieve knowledge-base chunks
        # ----------------------------------------------------

        try:
            search_questions = [question]

            if len(expected_sources) > 1:
                search_questions.extend([
                    "membership equipment rental discount policy",
                    "equipment rental charges",
                ])

            chunks = []

            for search_question in search_questions:
                chunks.extend(
                    search_knowledge_base(
                        question=search_question,
                        top_k=5,
                    )
                )

        except Exception:
            logger.exception(
                "Knowledge-base retrieval failed; "
                "continuing without retrieved chunks."
            )
            chunks = []

        # ----------------------------------------------------
        # Remember whether retrieval returned anything
        # ----------------------------------------------------

        retrieval_returned_chunks = bool(chunks)

        # ----------------------------------------------------
        # Restrict retrieved chunks to expected sources
        # ----------------------------------------------------

        if expected_sources:
            chunks = [
                chunk
                for chunk in chunks
                if chunk.get(
                    "metadata",
                    {},
                ).get("document_name")
                in expected_sources
            ]

        # ----------------------------------------------------
        # Deduplicate chunks
        # ----------------------------------------------------

        deduped = []
        seen_chunk_keys = set()

        for chunk in chunks:
            metadata = chunk.get("metadata") or {}

            text = (
                chunk.get("text") or ""
            ).strip()

            if not text:
                continue

            key = (
                metadata.get("document_name"),
                metadata.get("section"),
                text,
            )

            if key in seen_chunk_keys:
                continue

            seen_chunk_keys.add(key)
            deduped.append(chunk)

        chunks = deduped

        # ----------------------------------------------------
        # Opening-hours deterministic fallback
        # ----------------------------------------------------

        if (
            not chunks
            and not retrieval_returned_chunks
            and expected_source == "opening_hours.txt"
        ):
            fallback = _opening_hours_fallback(
                question,
                knowledge_base,
            )

            if fallback and fallback not in seen:
                answers.append(fallback)
                seen.add(fallback)

            continue

        # ----------------------------------------------------
        # Customer-facing source labels
        # ----------------------------------------------------

        source_label = {
            "opening_hours.txt": "Opening hours",
            "equipment_rental.txt": "Equipment charges",
            "membership.txt": "Membership benefits",
            "cancellation_policy.txt": "Cancellation policy",
            "pricing_and_payment.txt": "Pricing and payment",
            "waitlist_priority.txt": "Waitlist policy",
        }.get(
            expected_source,
            "Knowledge base",
        )

        # ----------------------------------------------------
        # Membership + equipment discount question
        # ----------------------------------------------------

        is_equipment_discount_question = (
            any(
                term in lowered_question
                for term in (
                    "membership",
                    "member",
                )
            )
            and any(
                term in lowered_question
                for term in (
                    "equipment",
                    "rental",
                    "football",
                )
            )
            and any(
                term in lowered_question
                for term in (
                    "discount",
                    "benefit",
                    "included",
                )
            )
        )

        if (
            is_equipment_discount_question
            and chunks
        ):
            answer = (
                "No. Membership discounts apply to facility "
                "bookings only.\n"
                "Equipment rental charges are separate and are "
                "not eligible for the membership discount."
            )

            if answer not in seen:
                answers.append(answer)
                seen.add(answer)

            continue

        # ----------------------------------------------------
        # No retrieved chunks
        # ----------------------------------------------------

        if not chunks:
            message = (
                f"{source_label}: I could not find that "
                "information in the knowledge base."
            )

            if message not in seen:
                answers.append(message)
                seen.add(message)

            continue

        # ----------------------------------------------------
        # Filter chunks by the specific entity/facility
        #
        # The document filter above answers:
        #
        #   "Which knowledge-base document?"
        #
        # This filter answers:
        #
        #   "Which section/entity inside that document?"
        #
        # Example:
        #
        #   Question -> badminton price
        #
        #   pricing_and_payment.txt contains:
        #       BADMINTON PRICING
        #       TENNIS PRICING
        #
        # We should keep BADMINTON PRICING only.
        # ----------------------------------------------------

        entity_groups = {
            "badminton": (
                "badminton",
                "badminton court",
                "badminton courts",
            ),
            "tennis": (
                "tennis",
                "tennis court",
                "tennis courts",
            ),
            "football": (
                "football",
                "football turf",
            ),
            "multipurpose": (
                "multipurpose",
                "multipurpose room",
            ),
        }

        requested_entities = []

        for entity_name, aliases in entity_groups.items():
            if any(
                re.search(
                    rf"\b{re.escape(alias)}\b",
                    lowered_question,
                )
                for alias in aliases
            ):
                requested_entities.append(entity_name)

        # ----------------------------------------------------
        # If a specific entity was requested, prefer chunks
        # containing that entity.
        #
        # For multiple requested entities, retain chunks that
        # match any of them.
        # ----------------------------------------------------

        if requested_entities and len(chunks) > 1:
            relevant_chunks = []

            for chunk in chunks:
                metadata = chunk.get("metadata") or {}

                text = (
                    chunk.get("text") or ""
                ).lower()

                section = (
                    metadata.get("section") or ""
                ).lower()

                searchable_text = (
                    f"{section} {text}"
                )

                matches_entity = False

                for entity in requested_entities:
                    aliases = entity_groups[entity]

                    if any(
                        re.search(
                            rf"\b{re.escape(alias)}\b",
                            searchable_text,
                        )
                        for alias in aliases
                    ):
                        matches_entity = True
                        break

                if matches_entity:
                    relevant_chunks.append(chunk)

            if relevant_chunks:
                chunks = relevant_chunks

        # ----------------------------------------------------
        # Build customer-facing context
        # ----------------------------------------------------

        context = "\n\n".join(
            chunk.get("text", "").strip()
            for chunk in chunks
            if chunk.get("text", "").strip()
        )

        # ----------------------------------------------------
        # Remove only the SECTION heading.
        #
        # Important:
        # Retrieved chunks can contain the section heading and
        # the actual content on the SAME LINE.
        # ----------------------------------------------------

        context = re.sub(
            r"(?im)^\s*SECTION:\s*[^:\n]*?(?=\s+(?:A|An|The|IF|If|All|Customers|Equipment|Badminton|Football|Tennis)\b)",
            "",
            context,
        )

        # ----------------------------------------------------
        # Remove standalone SECTION heading
        # ----------------------------------------------------

        context = re.sub(
            r"(?im)^\s*SECTION:\s*[^\n]*\s*$",
            "",
            context,
        )

        # ----------------------------------------------------
        # Normalize excessive blank lines
        # ----------------------------------------------------

        context = re.sub(
            r"\n{3,}",
            "\n\n",
            context,
        ).strip()

        answer = context or (
            "I could not find that information "
            "in the knowledge base."
        )

        if answer not in seen:
            answers.append(answer)
            seen.add(answer)

    return "\n\n".join(answers)


# ============================================================
# Update Session After Plan
# ============================================================

def _update_session_after_plan(state, plan):
    state.intent = plan["intent"]

    state.entities = plan["entities"].copy()

    state.pending_operation = (
        plan["intent"]
        if plan["status"] == "missing_information"
        else None
    )

    state.missing_fields = plan["missing_fields"].copy()


# ============================================================
# Resource Catalog Response
# ============================================================

def _resource_catalog_response():
    resources = Resource.select().order_by(
        Resource.resource_id
    )

    if not resources.exists():
        return "No turf resources are currently configured."

    lines = ["Available turf resources:"]

    for resource in resources:
        lines.append(
            f"- {resource.name} ({resource.resource_id}) - "
            f"₹{float(resource.hourly_rate):.2f}/hour"
        )

    return "\n".join(lines)


# ============================================================
# Greeting Responses
# ============================================================

GREETING_RESPONSES = (
    "Hey there! Great to have you here. I’m ready whenever you need help with a booking.",
    "Hello! I’m here whenever you need a court, a booking update, or just some turf information.",
    "Hi! Hope you’re having a good day. We can chat, or I can help with a booking whenever you’re ready.",
    "Hey! I’d be happy to help. You can describe any booking need in your own words.",
    "Welcome back! I’m here to make your turf booking experience easier whenever you need me.",
)


SOCIAL_RESPONSES = {
    "thanks": (
        "You’re very welcome! Let me know whenever you need a hand."
    ),
    "how_are_you": (
        "I’m doing well, thank you for asking! "
        "I’m ready to help whenever you are."
    ),
    "goodbye": (
        "Take care! I’ll be here when you’re ready "
        "to plan your next game."
    ),
}


OPENING_HOURS_BY_RESOURCE = {
    "BC1": "6:00 AM to 10:00 PM",
    "BC2": "6:00 AM to 10:00 PM",
    "FT1": "6:00 AM to 11:00 PM",
    "TC1": "6:00 AM to 9:00 PM",
    "MR1": "8:00 AM to 8:00 PM",
}


def _greeting_response(state):
    greeting_index = state.entities.get(
        "_greeting_index",
        0,
    )

    response = GREETING_RESPONSES[
        greeting_index % len(GREETING_RESPONSES)
    ]

    state.entities["_greeting_index"] = (
        greeting_index + 1
    )

    return response


def _social_response(message, state):
    """
    Return a warm response for casual conversation, if appropriate.

    Messages containing booking information must continue through
    the planner, even when they begin with a greeting such as
    "Hi, I need a tennis court".
    """

    lowered = re.sub(
        r"\s+",
        " ",
        (message or "").lower(),
    ).strip()

    meaningful_booking_signals = (
        "book",
        "reserve",
        "availability",
        "available",
        "free slot",
        "cancel",
        "reschedule",
        "price",
        "cost",
        "membership",
        "waitlist",
        "rental",
        "equipment",
        "court",
        "turf",
        "badminton",
        "tennis",
        "football",
        "multipurpose",
        "tomorrow",
        "today",
    )

    if any(
        signal in lowered
        for signal in meaningful_booking_signals
    ):
        return None

    name_match = re.fullmatch(
        r"(?:my name is|i am|i'm)\s+"
        r"([A-Za-z][A-Za-z .'-]{0,48})[!.]?",
        lowered,
    )

    if (
        name_match
        and "member" not in lowered
    ):
        name = " ".join(
            name_match.group(1).split()
        ).title()

        state.entities["customer_name"] = name

        return (
            f"Nice to meet you, {name}! "
            "I’m here whenever you need me."
        )

    if re.search(
        r"\b(?:bye|goodbye|see you|take care)\b",
        lowered,
    ):
        return SOCIAL_RESPONSES["goodbye"]

    if re.search(
        r"\b(?:thanks|thank you|thx)\b",
        lowered,
    ):
        return SOCIAL_RESPONSES["thanks"]

    if re.search(
        r"\bhow are you\b|\bhow's it going\b",
        lowered,
    ):
        return SOCIAL_RESPONSES["how_are_you"]

    greeting = re.match(
        r"^(?:hi+|hello+|hey+|good morning|"
        r"good afternoon|good evening)"
        r"(?:[!,. ]|there|everyone|bro|sir|ma'am)*$",
        lowered,
    )

    if greeting or re.fullmatch(
        r"can we (?:talk|chat)",
        lowered,
    ):
        return _greeting_response(state)

    return None


# ============================================================
# Availability Hours Response
# ============================================================

def _availability_hours_response(
    plan,
    user_message,
):
    """
    Give useful opening-hour guidance when no start time
    was supplied.
    """

    asks_for_time_options = bool(
        re.search(
            r"\b(?:which|what)\s+"
            r"(?:time|timing|slot)"
            r"|\btime slots?\b"
            r"|\btiming\b",
            (user_message or "").lower(),
        )
    )

    if (
        not asks_for_time_options
        or plan["intent"] != "availability"
    ):
        return None

    if plan["missing_fields"] != ["start_time"]:
        return None

    resource_id = plan["entities"].get(
        "resource_id"
    )

    hours = OPENING_HOURS_BY_RESOURCE.get(
        resource_id
    )

    if not hours:
        return None

    return (
        f"That facility is open from {hours}. "
        "Tell me the start time that works for you, "
        "and I’ll check whether it is free for your "
        "requested duration."
    )


# ============================================================
# Resolve Resource Type For Booking
# ============================================================

def _resolve_resource_type_for_booking(
    plan,
    state,
):
    """
    If the only missing field for a book_slot request is
    resource_id, but the customer already gave a resource_type
    plus date/time/duration, look up which resources of that
    type are actually free for that slot and either auto-fill
    resource_id, ask a specific clarifying question, or explain
    clearly if none are free.

    Mutates plan in place when it can complete it.
    Returns a response string to send immediately, or None
    to let normal planning continue.
    """

    entities = plan["entities"]

    if plan["intent"] != "book_slot":
        return None

    if plan["missing_fields"] != ["resource_id"]:
        return None

    resource_type = entities.get(
        "resource_type"
    )

    if not resource_type:
        return None

    required_for_lookup = (
        entities.get("booking_date"),
        entities.get("start_time"),
        entities.get("duration_minutes"),
    )

    if any(
        value is None
        for value in required_for_lookup
    ):
        return None

    availability = dispatch_tool(
        "check_availability",
        {
            "booking_date": entities["booking_date"],
            "start_time": entities["start_time"],
            "duration_minutes": entities[
                "duration_minutes"
            ],
            "resource_type": resource_type,
        },
    )

    if (
        not isinstance(availability, dict)
        or not availability.get("success")
    ):
        return None

    free_resources = (
        availability.get("resources") or []
    )

    if len(free_resources) == 0:
        return (
            f"No {resource_type} courts are free "
            "at that time. Would you like to try "
            "a different time, or join the waitlist?"
        )

    if len(free_resources) == 1:
        resource_id = free_resources[0][
            "resource_id"
        ]

        entities["resource_id"] = resource_id

        plan["missing_fields"] = []
        plan["status"] = "ready"

        state.entities["resource_id"] = resource_id

        return None

    options = ", ".join(
        f"{resource['name']} "
        f"({resource['resource_id']})"
        for resource in free_resources
    )

    return (
        f"There are {len(free_resources)} "
        f"{resource_type} courts free at that time: "
        f"{options}. Which one would you like?"
    )


# ============================================================
# Remember Tool Result
# ============================================================

def _remember_tool_result(
    state,
    tool_name,
    result,
):
    if not isinstance(result, dict):
        return

    if (
        tool_name == "book_slot"
        and result.get("success")
    ):
        state.last_booking_id = result.get(
            "booking_id"
        )

        state.entities.update({
            "booking_id": result.get(
                "booking_id"
            ),
            "resource_id": result.get(
                "resource_id"
            ),
            "booking_date": result.get(
                "booking_date"
            ),
            "start_time": result.get(
                "start_time"
            ),
            "duration_minutes": result.get(
                "duration_minutes"
            ),
        })


# ============================================================
# Run Planned Tool
# ============================================================

def _run_planned_tool(
    plan,
    state,
):
    tool_name = plan["tool"]

    arguments = planner_tool_arguments(
        plan
    )

    logger.info(
        "final tool arguments: "
        "intent=%s resource_type=%s resource_id=%s "
        "date=%s time=%s duration=%s arguments=%s",
        plan.get("intent"),
        plan.get("entities", {}).get(
            "resource_type"
        ),
        plan.get("entities", {}).get(
            "resource_id"
        ),
        plan.get("entities", {}).get(
            "booking_date"
        ),
        plan.get("entities", {}).get(
            "start_time"
        ),
        plan.get("entities", {}).get(
            "duration_minutes"
        ),
        arguments,
    )

    result = dispatch_tool(
        tool_name,
        arguments,
    )

    # A failed booking must not erase the active booking context.
    # The customer may want to correct the resource or another
    # booking detail in the next turn, so keep the booking
    # operation pending.

    if (
        tool_name == "book_slot"
        and isinstance(result, dict)
        and result.get("success") is False
    ):
        state.intent = "book_slot"
        state.pending_operation = "book_slot"

        state.missing_fields = [
            field
            for field in (
                "customer_phone",
                "booking_date",
                "start_time",
                "duration_minutes",
                "resource_id",
            )
            if not state.entities.get(field)
        ]

    _remember_tool_result(
        state,
        tool_name,
        result,
    )

    deterministic_response = (
        handle_deterministic_result(
            tool_name,
            result,
        )
    )

    if deterministic_response is not None:
        return deterministic_response

    if (
        isinstance(result, dict)
        and result.get("success") is False
    ):
        return format_tool_failure(
            tool_name,
            result,
        )

    return None


# ============================================================
# Out Of Domain
# ============================================================

OUT_OF_DOMAIN_RESPONSE = (
    "I can help with turf availability, bookings, "
    "cancellations, rescheduling, pricing, equipment "
    "rental, memberships, and waitlists."
)


# ============================================================
# Run Agent
# ============================================================

def run_agent(
    user_message,
    session_id="default",
):
    state = session_store.get(
        session_id
    )

    lowered = (
        user_message or ""
    ).lower()

    # ========================================================
    # Memory Question
    # ========================================================

    memory_question = (
        "what" in lowered
        and any(
            term in lowered
            for term in (
                "phone number",
                "phone",
                "name",
                "customer details",
                "previous conversation",
                "earlier",
                "before",
                "last time",
            )
        )
        and any(
            term in lowered
            for term in (
                "provided",
                "gave",
                "used",
                "entered",
                "remember",
                "earlier",
                "previous",
                "before",
            )
        )
    )

    if memory_question:
        customer_phone = state.entities.get(
            "customer_phone"
        )

        customer_name = state.entities.get(
            "customer_name"
        )

        if customer_phone or customer_name:
            response_parts = []

            if customer_phone:
                response_parts.append(
                    f"Your phone number is {customer_phone}."
                )

            if customer_name:
                response_parts.append(
                    f"Your name is {customer_name}."
                )

            return " ".join(response_parts)

        return (
            "I don’t have any customer details from "
            "the previous conversation. Please provide "
            "your phone number if you want to make a booking."
        )

    # ========================================================
    # Cricket Handling
    # ========================================================

    if (
        re.search(
            r"\bcricket\b",
            lowered,
        )
        and re.search(
            r"\b(?:ground|court|turf|facility|"
            r"facilities|book|reserve)\b",
            lowered,
        )
    ):
        return (
            "We do not currently offer a cricket ground. "
            "I can help with badminton courts, tennis, "
            "football turf, and the multipurpose room."
        )

    # ========================================================
    # Social Conversation
    # ========================================================

    social_response = _social_response(
        user_message,
        state,
    )

    if social_response is not None:
        return social_response

    # ========================================================
    # Equipment Follow-up
    # ========================================================

    equipment_reference = state.entities.get(
        "equipment_id"
    )

    if (
        equipment_reference
        and re.search(
            r"\b(?:book|rent|reserve)\s+"
            r"(?:it|them|that)\b",
            lowered,
        )
    ):
        state.intent = "rent_equipment"
        state.pending_operation = "rent_equipment"
        state.missing_fields = ["booking_id"]

        return (
            "Sure — I can add that equipment to your "
            "confirmed booking. Please share the booking ID."
        )

    # ========================================================
    # Resource Catalog
    # ========================================================

    if (
        re.search(
            r"\b(?:available|availability)\b",
            lowered,
        )
        and re.search(
            r"\b(?:resource|resources|rsources|facility|"
            r"facilities|court|courts|turf|turfs)\b",
            lowered,
        )
        and not re.search(
            r"\b(?:today|tomorrow|date|am|pm|"
            r"hours?|minutes?)\b",
            lowered,
        )
    ):
        return _resource_catalog_response()

    # ========================================================
    # Planner
    # ========================================================

    plan = plan_message(
        user_message,
        state=state,
    )

    _update_session_after_plan(
        state,
        plan,
    )

    # ========================================================
    # Out Of Domain
    # ========================================================

    if plan["status"] == "out_of_domain":
        return OUT_OF_DOMAIN_RESPONSE

    # ========================================================
    # Missing Information
    # ========================================================

    if plan["status"] == "missing_information":
        availability_hours = (
            _availability_hours_response(
                plan,
                user_message,
            )
        )

        if availability_hours is not None:
            return availability_hours

        clarification = (
            _resolve_resource_type_for_booking(
                plan,
                state,
            )
        )

        if clarification is not None:
            return clarification

        # plan may have been completed in place by
        # the resolver above.

        _update_session_after_plan(
            state,
            plan,
        )

        if plan["status"] == "missing_information":
            return missing_information_response(
                plan
            )

    # ========================================================
    # Informational Question
    # ========================================================

    if plan["intent"] == "informational":
        return format_informational_answers(
            plan["entities"]["questions"]
        )

    # ========================================================
    # Planned Tool
    # ========================================================

    if plan["tool"] != "search_knowledge_base":
        response = _run_planned_tool(
            plan,
            state,
        )

        if response is not None:
            return response

    # ========================================================
    # Ollama Messages
    # ========================================================

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": user_message,
        },
    ]

    tool_definitions = get_tool_definitions()

    # ========================================================
    # DIY AGENT LOOP
    # ========================================================

    for _ in range(5):

        # ----------------------------------------------------
        # Ask Ollama
        # ----------------------------------------------------

        response = chat(
            messages=messages,
            tools=tool_definitions,
        )

        assistant_message = response.message

        # ----------------------------------------------------
        # Add assistant response to conversation
        # ----------------------------------------------------

        messages.append(
            assistant_message
        )

        # ----------------------------------------------------
        # No tool requested
        # ----------------------------------------------------

        if not assistant_message.tool_calls:
            return assistant_message.content

        # ----------------------------------------------------
        # Execute requested tools
        # ----------------------------------------------------

        for tool_call in assistant_message.tool_calls:
            tool_name = (
                tool_call.function.name
            )

            arguments = (
                tool_call.function.arguments
            )

            # ------------------------------------------------
            # Normalize arguments
            # ------------------------------------------------

            arguments = normalize_tool_arguments(
                tool_name,
                arguments,
                user_message,
            )

            # ------------------------------------------------
            # Dispatch tool
            #
            # tool_dispatcher.py handles logging.
            # ------------------------------------------------

            tool_result = dispatch_tool(
                tool_name,
                arguments,
            )

            # ------------------------------------------------
            # Deterministic response for critical operations
            # ------------------------------------------------

            deterministic_response = (
                handle_deterministic_result(
                    tool_name,
                    tool_result,
                )
            )

            # ------------------------------------------------
            # Return deterministic result immediately
            #
            # IMPORTANT:
            #
            # Critical results are NOT sent back to Ollama.
            # ------------------------------------------------

            if deterministic_response is not None:
                return deterministic_response

            # ------------------------------------------------
            # Convert tool result to JSON
            # ------------------------------------------------

            tool_result_json = json.dumps(
                tool_result,
                default=str,
            )

            # ------------------------------------------------
            # Send non-deterministic tool result to Ollama
            # ------------------------------------------------

            messages.append(
                {
                    "role": "tool",
                    "content": tool_result_json,
                }
            )

    return (
        "I could not complete that request because "
        "the assistant exceeded its response limit. "
        "Please try again with a shorter request."
    )