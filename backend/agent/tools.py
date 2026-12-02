import logging
from pydantic import ValidationError

logger = logging.getLogger(__name__)

# ============================================================
# Existing Python Functions
# ============================================================

from backend.tools.availability import (
    check_availability
)

from backend.tools.pricing import (
    calculate_price
)

from backend.tools.booking import (
    book_slot
)

from backend.tools.booking_status import (
    get_booking_status
)

from backend.tools.cancellation import (
    cancel_booking
)

from backend.tools.reschedule import (
    reschedule_booking
)

from backend.tools.customer import (
    get_customer_bookings,
    get_customer,
    normalize_phone_number,
    normalize_customer_name
)

from backend.tools.membership import (
    check_membership
)

from backend.tools.equipment_rental import (
    rent_equipment
)

from backend.tools.waitlist import (
    get_waitlist_status,
    allocate_waitlist_slot
)

from backend.database.repositories.waitlist_repository import (
    add_to_waitlist
)
from backend.database.repositories.resource_repository import (
    ResourceRepository
)

from datetime import datetime
from uuid import uuid4

from backend.rag.retriever import (
    search_knowledge_base
)


# ============================================================
# Pydantic Schemas
# ============================================================

from backend.agent.tool_schemas import (
    CheckAvailabilityInput,
    CalculatePriceInput,
    BookSlotInput,
    BookingStatusInput,
    CancelBookingInput,
    RescheduleBookingInput,
    CustomerBookingsInput,
    KnowledgeSearchInput,
    MembershipInput,
    EquipmentRentalInput,
    WaitlistRegistrationInput,
    WaitlistStatusInput,
    WaitlistAllocationInput
)


# ============================================================
# TOOL 1 — CHECK AVAILABILITY
# ============================================================

def _validate_resource_id(resource_id):
    resource = ResourceRepository.get_resource_by_id(resource_id)
    if resource is not None:
        return None

    supported_ids = sorted(
        item.resource_id
        for item in ResourceRepository.get_all_resources()
    )
    return (
        f"Resource {resource_id} does not exist. Supported resource IDs "
        f"are {', '.join(supported_ids[:-1])}, and {supported_ids[-1]}."
    )

def availability_tool(arguments):
    """
    Validate arguments and check resource availability.

    Returns an explicit result:

        available = True
            -> requested resource/time is available

        available = False
            -> requested resource/time is not available

    The underlying check_availability() function returns
    a list of available resources.
    """

    # --------------------------------------------------------
    # Validate arguments
    # --------------------------------------------------------

    try:

        validated = CheckAvailabilityInput.model_validate(
            arguments
        )

        if validated.resource_id:
            resource_error = _validate_resource_id(validated.resource_id)
            if resource_error:
                return {
                    "success": False,
                    "error": resource_error
                }

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    # --------------------------------------------------------
    # Execute availability check
    # --------------------------------------------------------

    try:

        available_resources = check_availability(
            booking_date=validated.booking_date,
            start_time=validated.start_time,
            duration_minutes=validated.duration_minutes,
            resource_type=validated.resource_type,
            resource_id=validated.resource_id,
            exclude_booking_id=validated.exclude_booking_id
        )

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }

    # --------------------------------------------------------
    # Convert result into explicit availability status
    # --------------------------------------------------------

    is_available = len(available_resources) > 0

    return {

        "success": True,

        "available": is_available,

        "booking_date": str(
            validated.booking_date
        ),

        "start_time": str(
            validated.start_time
        ),

        "duration_minutes": validated.duration_minutes,

        "resource_type": validated.resource_type,

        "resource_id": validated.resource_id,

        "resources": available_resources
    }


# ============================================================
# TOOL 2 — CALCULATE PRICE
# ============================================================

def pricing_tool(arguments):

    try:

        data = CalculatePriceInput.model_validate(
            arguments
        )

        resource_error = _validate_resource_id(data.resource_id)
        if resource_error:
            return {
                "success": False,
                "error": resource_error
            }

        return calculate_price(
            resource_id=data.resource_id,
            booking_date=data.booking_date,
            start_time=data.start_time,
            duration_minutes=data.duration_minutes,
            is_member=data.is_member
        )

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 3 — BOOK SLOT
# ============================================================

def booking_tool(arguments):

    try:

        data = BookSlotInput.model_validate(
            arguments
        )

        resource_error = _validate_resource_id(data.resource_id)
        if resource_error:
            return {
                "success": False,
                "error": resource_error
            }

        if data.is_member:
            membership = check_membership(
                data.customer_phone
            )

            if not membership.get("is_member"):
                return {
                    "success": False,
                    "error": (
                        "Active membership could not be verified "
                        "for the registered phone number."
                    )
                }

        phone_received = data.customer_phone
        name_received = data.customer_name
        normalized_phone = normalize_phone_number(phone_received)
        normalized_name = normalize_customer_name(name_received) if name_received else None

        logger.info(
            "booking validation inputs: phone_received=%s name_received=%s normalized_phone=%s normalized_name=%s",
            phone_received,
            name_received,
            normalized_phone,
            normalized_name,
        )

        if data.customer_name:
            customer = get_customer(phone=normalized_phone)

            logger.info(
                "customer lookup for booking validation: %s",
                customer,
            )

            if not customer.get("success"):
                return customer

            registered_name = normalize_customer_name(customer.get("name", ""))
            normalized_registered_name = registered_name.casefold()
            incoming_name = normalize_customer_name(normalized_name).casefold() if normalized_name else ""
            comparison_result = normalized_registered_name == incoming_name

            logger.info(
                "customer comparison: normalized_registered_name=%s normalized_supplied_name=%s comparison_result=%s",
                normalized_registered_name,
                incoming_name,
                comparison_result,
            )

            if not comparison_result:
                return {
                    "success": False,
                    "error": (
                        "The supplied customer name does not match "
                        "the registered phone number."
                    ),
                    "customer_name_verified": False,
                    "phone_received": phone_received,
                    "name_received": name_received,
                    "normalized_phone": normalized_phone,
                    "normalized_name": normalized_name,
                    "customer_returned": customer,
                    "normalized_registered_name": normalized_registered_name,
                    "normalized_supplied_name": incoming_name,
                    "comparison_result": comparison_result,
                }

        return book_slot(
            customer_phone=normalized_phone,
            resource_id=data.resource_id,
            booking_date=data.booking_date,
            start_time=data.start_time,
            duration_minutes=data.duration_minutes,
            is_member=data.is_member
        )

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 4 — BOOKING STATUS
# ============================================================

def booking_status_tool(arguments):

    try:

        data = BookingStatusInput.model_validate(
            arguments
        )

        return get_booking_status(
            booking_id=data.booking_id
        )

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 5 — CANCEL BOOKING
# ============================================================

def cancellation_tool(arguments):

    try:

        data = CancelBookingInput.model_validate(
            arguments
        )

        return cancel_booking(
            booking_id=data.booking_id
        )

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 6 — RESCHEDULE BOOKING
# ============================================================

def reschedule_tool(arguments):

    try:

        data = RescheduleBookingInput.model_validate(
            arguments
        )

        return reschedule_booking(
            booking_id=data.booking_id,
            new_date=data.new_date,
            new_start_time=data.new_start_time,
            is_member=data.is_member
        )

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 7 — CUSTOMER BOOKINGS
# ============================================================

def customer_bookings_tool(arguments):

    try:

        data = CustomerBookingsInput.model_validate(
            arguments
        )

        return get_customer_bookings(
            phone=data.phone
        )

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 8 — MEMBERSHIP
# ============================================================

def membership_tool(arguments):

    try:
        data = MembershipInput.model_validate(arguments)
        return check_membership(data.phone)

    except ValidationError as error:
        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:
        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 9 — EQUIPMENT RENTAL
# ============================================================

def equipment_rental_tool(arguments):

    try:
        data = EquipmentRentalInput.model_validate(arguments)
        return rent_equipment(
            booking_id=data.booking_id,
            equipment_id=data.equipment_id,
            quantity=data.quantity
        )

    except ValidationError as error:
        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:
        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 10 — WAITLIST REGISTRATION
# ============================================================

def waitlist_registration_tool(arguments):

    try:
        data = WaitlistRegistrationInput.model_validate(arguments)
        membership = check_membership(data.customer_phone)

        if not membership.get("success"):
            return membership

        customer_id = membership["customer_id"]
        booking_date = datetime.strptime(
            data.booking_date,
            "%Y-%m-%d"
        ).date()
        start_time = datetime.strptime(
            data.start_time,
            "%H:%M"
        ).time()
        entry = add_to_waitlist(
            waitlist_id=f"WL-{uuid4().hex[:8].upper()}",
            customer_id=customer_id,
            resource_id=data.resource_id,
            booking_date=booking_date,
            start_time=start_time,
            duration_minutes=data.duration_minutes,
            is_member=membership.get("is_member", False)
        )

        return {
            "success": True,
            "status": entry.status,
            "waitlist_id": entry.waitlist_id,
            "customer_id": customer_id,
            "resource_id": data.resource_id,
            "booking_date": data.booking_date,
            "start_time": data.start_time,
            "duration_minutes": data.duration_minutes,
            "is_member": entry.is_member
        }

    except ValidationError as error:
        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except (ValueError, TypeError) as error:
        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 11 — WAITLIST STATUS
# ============================================================

def waitlist_status_tool(arguments):

    try:
        data = WaitlistStatusInput.model_validate(arguments)
        return get_waitlist_status(data.customer_phone)

    except ValidationError as error:
        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }


# ============================================================
# TOOL 12 — WAITLIST ALLOCATION
# ============================================================

def waitlist_allocation_tool(arguments):

    try:
        data = WaitlistAllocationInput.model_validate(arguments)
        booking_date = datetime.strptime(
            data.booking_date,
            "%Y-%m-%d"
        ).date()
        start_time = datetime.strptime(
            data.start_time,
            "%H:%M"
        ).time()
        return allocate_waitlist_slot(
            resource_id=data.resource_id,
            booking_date=booking_date,
            start_time=start_time
        )

    except ValidationError as error:
        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except (ValueError, TypeError) as error:
        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL 10 — KNOWLEDGE BASE SEARCH
# ============================================================

def knowledge_search_tool(arguments):

    try:

        data = KnowledgeSearchInput.model_validate(
            arguments
        )

        retrieved_chunks = search_knowledge_base(
            question=data.question,
            top_k=data.top_k
        )

        retrieved_context = "\n\n".join(
            chunk["text"]
            for chunk in retrieved_chunks
        )

        print("\n========== RETRIEVED CONTEXT ==========")
        print(retrieved_context)
        print("========================================")

        return retrieved_chunks

    except ValidationError as error:

        return {
            "success": False,
            "error": "Invalid tool arguments.",
            "details": error.errors()
        }

    except ValueError as error:

        return {
            "success": False,
            "error": str(error)
        }


# ============================================================
# TOOL METADATA
# ============================================================

availability_tool.input_model = CheckAvailabilityInput

availability_tool.description = (
    "Check which turf or court resources are available "
    "for a specific date, time, and duration. "
    "A resource is unavailable when the requested slot "
    "conflicts with an existing booking or its required "
    "10-minute buffer."
)


pricing_tool.input_model = CalculatePriceInput

pricing_tool.description = (
    "Calculate the booking price for a turf or court, "
    "including applicable peak surcharge and membership discount."
)


booking_tool.input_model = BookSlotInput

booking_tool.description = (
    "Create a confirmed turf or court booking for a customer."
)


booking_status_tool.input_model = BookingStatusInput

booking_status_tool.description = (
    "Get the current status and details of an existing booking."
)


cancellation_tool.input_model = CancelBookingInput

cancellation_tool.description = (
    "Cancel an existing booking according to the cancellation policy."
)


reschedule_tool.input_model = RescheduleBookingInput

reschedule_tool.description = (
    "Reschedule an existing booking to a new date and start time."
)


customer_bookings_tool.input_model = CustomerBookingsInput

customer_bookings_tool.description = (
    "Retrieve the booking history for a customer using their phone number."
)


membership_tool.input_model = MembershipInput

membership_tool.description = (
    "Check whether a registered customer has an active membership."
)


equipment_rental_tool.input_model = EquipmentRentalInput

equipment_rental_tool.description = (
    "Rent equipment for an existing confirmed booking."
)


waitlist_registration_tool.input_model = WaitlistRegistrationInput
waitlist_registration_tool.description = (
    "Register a verified customer for an unavailable waitlist slot."
)


waitlist_status_tool.input_model = WaitlistStatusInput
waitlist_status_tool.description = (
    "View a customer's active and historical waitlist entries."
)


waitlist_allocation_tool.input_model = WaitlistAllocationInput
waitlist_allocation_tool.description = (
    "Offer a released slot to the highest-priority waitlist entry."
)


knowledge_search_tool.input_model = KnowledgeSearchInput

knowledge_search_tool.description = (
    "Search the turf knowledge base for information about "
    "pricing, membership, equipment, opening hours, rules, "
    "cancellation, and rescheduling."
)


# ============================================================
# TOOL REGISTRY
# ============================================================

TOOL_FUNCTIONS = {

    "check_availability":
        availability_tool,

    "calculate_price":
        pricing_tool,

    "book_slot":
        booking_tool,

    "get_booking_status":
        booking_status_tool,

    "cancel_booking":
        cancellation_tool,

    "reschedule_booking":
        reschedule_tool,

    "get_customer_bookings":
        customer_bookings_tool,

    "check_membership":
        membership_tool,

    "rent_equipment":
        equipment_rental_tool,

    "add_to_waitlist":
        waitlist_registration_tool,

    "get_waitlist_status":
        waitlist_status_tool,

    "allocate_waitlist":
        waitlist_allocation_tool,

    "search_knowledge_base":
        knowledge_search_tool
}