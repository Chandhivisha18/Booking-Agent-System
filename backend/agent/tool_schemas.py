from pydantic import BaseModel, Field


# ============================================================
# Check Availability
# ============================================================

class CheckAvailabilityInput(BaseModel):

    booking_date: str = Field(
        description="Date of the booking in YYYY-MM-DD format."
    )

    start_time: str = Field(
        description="Starting time of the booking in HH:MM format."
    )

    duration_minutes: int = Field(
        description="Booking duration in minutes."
    )

    resource_type: str | None = Field(
        default=None,
        description=(
            "Type of resource requested, such as "
            "badminton, football, tennis, or indoor."
        )
    )

    resource_id: str | None = Field(
        default=None,
        description=(
            "Specific resource ID, such as BC1, BC2, "
            "FT1, TC1, or MR1."
        )
    )

    exclude_booking_id: str | None = Field(
        default=None,
        description=(
            "Booking ID to exclude from availability checking. "
            "Used mainly when rescheduling an existing booking."
        )
    )


# ============================================================
# Calculate Price
# ============================================================

class CalculatePriceInput(BaseModel):

    resource_id: str = Field(
        description="Resource ID such as BC1, BC2, FT1, TC1, or MR1."
    )

    booking_date: str = Field(
        description="Date of the booking in YYYY-MM-DD format."
    )

    start_time: str = Field(
        description="Starting time in HH:MM format."
    )

    duration_minutes: int = Field(
        description="Booking duration in minutes."
    )

    is_member: bool = Field(
        default=False,
        description="Whether the customer is an active member."
    )


# ============================================================
# Book Slot
# ============================================================

class BookSlotInput(BaseModel):

    customer_phone: str = Field(
        description="Customer phone number."
    )

    customer_name: str | None = Field(
        default=None,
        description="Registered customer name, when supplied."
    )

    resource_id: str = Field(
        description="Resource ID such as BC1, BC2, FT1, TC1, or MR1."
    )

    booking_date: str = Field(
        description="Date of the booking in YYYY-MM-DD format."
    )

    start_time: str = Field(
        description="Starting time in HH:MM format."
    )

    duration_minutes: int = Field(
        description="Booking duration in minutes."
    )

    is_member: bool = Field(
        default=False,
        description="Whether the customer is an active member."
    )


# ============================================================
# Booking Status
# ============================================================

class BookingStatusInput(BaseModel):

    booking_id: str = Field(
        description="Booking ID such as BKG-12345678."
    )


# ============================================================
# Cancel Booking
# ============================================================

class CancelBookingInput(BaseModel):

    booking_id: str = Field(
        description="Booking ID to cancel."
    )


# ============================================================
# Reschedule Booking
# ============================================================

class RescheduleBookingInput(BaseModel):

    booking_id: str = Field(
        description="Existing booking ID to reschedule."
    )

    new_date: str = Field(
        description="New booking date in YYYY-MM-DD format."
    )

    new_start_time: str = Field(
        description="New starting time in HH:MM format."
    )

    is_member: bool = Field(
        default=False,
        description="Whether the customer is an active member."
    )


# ============================================================
# Customer Booking History
# ============================================================

class CustomerBookingsInput(BaseModel):

    phone: str = Field(
        description="Customer phone number."
    )


# ============================================================
# Membership
# ============================================================

class MembershipInput(BaseModel):

    phone: str = Field(
        description="Registered customer phone number."
    )


# ============================================================
# Equipment Rental
# ============================================================

class EquipmentRentalInput(BaseModel):

    booking_id: str = Field(
        description="Confirmed booking ID for the rental."
    )

    equipment_id: str = Field(
        description="Equipment ID such as EQ-FB or EQ-BR."
    )

    quantity: int = Field(
        description="Number of equipment units to rent."
    )


# ============================================================
# Waitlist
# ============================================================

class WaitlistRegistrationInput(BaseModel):

    customer_phone: str = Field(
        description="Registered customer phone number."
    )

    resource_id: str = Field(
        description="Resource ID such as BC1 or FT1."
    )

    booking_date: str = Field(
        description="Requested date in YYYY-MM-DD format."
    )

    start_time: str = Field(
        description="Requested start time in HH:MM format."
    )

    duration_minutes: int = Field(
        default=60,
        description="Requested duration in minutes."
    )


class WaitlistStatusInput(BaseModel):

    customer_phone: str = Field(
        description="Registered customer phone number."
    )


class WaitlistAllocationInput(BaseModel):

    resource_id: str = Field(
        description="Released resource ID."
    )

    booking_date: str = Field(
        description="Released booking date in YYYY-MM-DD format."
    )

    start_time: str = Field(
        description="Released start time in HH:MM format."
    )


# ============================================================
# Knowledge Base Search
# ============================================================

class KnowledgeSearchInput(BaseModel):

    question: str = Field(
        description="Question to search in the turf knowledge base."
    )

    top_k: int = Field(
        default=3,
        description="Number of relevant knowledge-base chunks to retrieve."
    )