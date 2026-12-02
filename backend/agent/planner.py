import logging
import re
from datetime import date, datetime, timedelta

from backend.agent.session import ConversationState
from backend.date_utils import current_date

logger = logging.getLogger(__name__)


RESOURCE_ALIASES = {
    "badminton court 1": "BC1",
    "badminton court 2": "BC2",
    "football turf a": "FT1",
    "tennis court 1": "TC1",
    "tennis court": "TC1",
    "tennis": "TC1",
    "multipurpose room": "MR1",
    "multi-purpose room": "MR1",
    "multi purpose room": "MR1",
    # Common Whisper variations heard in voice input.
    "multiple program": "MR1",
    "multiple room": "MR1",
    "multipurpose role": "MR1",
    "multipurpose roll": "MR1",
    "multipurpose road": "MR1",
    "multiple bus room": "MR1",
    "emr1": "MR1"
}

RESOURCE_IDS = {"BC1", "BC2", "FT1", "TC1", "MR1"}
RESOURCE_TYPES = {
    "badminton": "badminton",
    "football": "football",
    "tennis": "tennis",
    "indoor": "indoor",
    "multipurpose room": "indoor"
}

# These facility types have exactly one bookable resource in this project, so
# a customer should not have to know an internal ID such as FT1 to book them.
DEFAULT_RESOURCE_BY_TYPE = {
    "football": "FT1",
    "tennis": "TC1",
    "indoor": "MR1",
}


INTENT_TO_TOOL = {
    "availability": "check_availability",
    "book_slot": "book_slot",
    "cancel_booking": "cancel_booking",
    "reschedule_booking": "reschedule_booking",
    "booking_status": "get_booking_status",
    "booking_history": "get_customer_bookings",
    "calculate_price": "calculate_price",
    "rent_equipment": "rent_equipment",
    "membership": "check_membership",
    "waitlist_register": "add_to_waitlist",
    "waitlist_status": "get_waitlist_status",
    "waitlist_allocate": "allocate_waitlist"
}

INFORMATIONAL_INTENT = "informational"


REQUIRED_FIELDS = {
    "availability": [
        "booking_date",
        "start_time",
        "duration_minutes"
    ],
    "book_slot": [
        "customer_phone",
        "resource_id",
        "booking_date",
        "start_time",
        "duration_minutes"
    ],
    "cancel_booking": ["booking_id"],
    "reschedule_booking": [
        "booking_id",
        "new_date",
        "new_start_time"
    ],
    "booking_status": ["booking_id"],
    "booking_history": ["customer_phone"],
    "calculate_price": [
        "resource_id",
        "booking_date",
        "start_time",
        "duration_minutes"
    ],
    "rent_equipment": [
        "booking_id",
        "equipment_id",
        "quantity"
    ],
    "membership": ["customer_phone"],
    "waitlist_register": [
        "customer_phone",
        "resource_id",
        "booking_date",
        "start_time"
    ],
    "waitlist_status": ["customer_phone"],
    "waitlist_allocate": [
        "resource_id",
        "booking_date",
        "start_time"
    ]
}


FIELD_LABELS = {
    "customer_phone": "registered customer phone number",
    "resource_id": "resource or facility",
    "booking_date": "booking date",
    "start_time": "start time",
    "duration_minutes": "duration",
    "booking_id": "booking ID",
    "new_date": "new date",
    "new_start_time": "new start time",
    "equipment_id": "equipment",
    "quantity": "quantity"
}


def _parse_resource(text):
    upper = text.upper()

    spaced_id = re.search(r"\b(BC|FT|MR|TC)\s*[- ]?\s*([12])\b", upper)
    if spaced_id:
        resource_id = "".join(spaced_id.groups())
        if resource_id in RESOURCE_IDS:
            return resource_id

    for resource_id in RESOURCE_IDS:
        if re.search(rf"\b{resource_id}\b", upper):
            return resource_id

    lowered = text.lower()

    # Whisper may spell the multipurpose-room resource ID as "M-R-1".
    if re.search(r"\bm\s*-\s*r\s*-\s*1\b", lowered):
        return "MR1"

    # Accept hyphenated and unhyphenated forms of the facility name.
    if re.search(r"\bmulti\s*-?\s*purpose\s+room\b", lowered):
        return "MR1"

    # Accept common natural typing variations such as "badmintton court 1".
    badminton_court = re.search(
        r"\bbadmint+on\s+court\s*([12])\b",
        lowered,
    )
    if badminton_court:
        return f"BC{badminton_court.group(1)}"

    if re.search(r"\b(?:first|1st)\s+badmint+on\s+court\b|"
                 r"\bbadmint+on\s+(?:court\s+)?(?:one|1st|first)\b", lowered):
        return "BC1"
    if re.search(r"\b(?:second|2nd)\s+badmint+on\s+court\b|"
                 r"\bbadmint+on\s+(?:court\s+)?(?:two|2nd|second)\b", lowered):
        return "BC2"
    if re.search(r"\bfootball\s+(?:court|turf)(?:\s+a|\s+1)?\b", lowered):
        return "FT1"

    # Whisper can mishear "court" as "coat". Only accept this
    # correction when it is explicitly attached to badminton.
    if re.search(r"\bbadmint+on\s+(?:coat|coats)\b", lowered):
        return "BC1"

    for alias, resource_id in RESOURCE_ALIASES.items():
        if alias in lowered:
            return resource_id

    match = re.search(r"\b([A-Z]{2}\d+)\b", upper)
    if match:
        return match.group(1)

    return None


def _parse_resource_type(text):
    lowered = text.lower()

    if re.search(r"\bbadmint+on\b", lowered):
        return "badminton"

    if re.search(r"\b(?:multiple|multipurpose)\s+(?:program|room|role|roll|road|bus)\b", lowered):
        return "indoor"

    for label, resource_type in RESOURCE_TYPES.items():
        if re.search(rf"\b{re.escape(label)}\b", lowered):
            return resource_type

    return None


def parse_relative_date(text, current_date_value=None):
    reference_date = current_date_value or current_date()

    if re.search(r"\bday after tomorrow\b", text, re.IGNORECASE):
        return reference_date + timedelta(days=2)

    relative_match = re.search(
        r"\b(?:exactly\s+)?(\d+)\s+days?\s+from\s+today\b",
        text,
        re.IGNORECASE
    )
    if relative_match:
        return reference_date + timedelta(
            days=int(relative_match.group(1))
        )

    if re.search(r"\btomorrow\b", text, re.IGNORECASE):
        return reference_date + timedelta(days=1)

    if re.search(r"\btoday\b", text, re.IGNORECASE):
        return reference_date

    weekday_match = re.search(
        r"\b(?:this|next|coming)\s+"
        r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        text,
        re.IGNORECASE,
    )
    if weekday_match:
        weekdays = {
            "monday": 0, "tuesday": 1, "wednesday": 2,
            "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
        }
        target = weekdays[weekday_match.group(1).lower()]
        offset = (target - reference_date.weekday()) % 7
        if weekday_match.group(0).lower().startswith("next"):
            offset = offset or 7
        return reference_date + timedelta(days=offset)

    return None


def _parse_date(text, today=None):
    today = today or current_date()
    match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)

    if match:
        try:
            return str(date.fromisoformat(match.group(1)))
        except ValueError:
            return None

    match = re.search(
        r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})(?!\d)",
        text
    )

    if match:
        try:
            return str(date(
                int(match.group(3)),
                int(match.group(2)),
                int(match.group(1))
            ))
        except ValueError:
            return None

    relative_date = parse_relative_date(text, today)
    if relative_date:
        return str(relative_date)

    return None


def _parse_time(text):
    # --------------------------------------------------------
    # Special natural-language times
    # --------------------------------------------------------

    if re.search(r"\bnoon\b", text, re.IGNORECASE):
        return "12:00"

    if re.search(r"\bmidnight\b", text, re.IGNORECASE):
        return "00:00"

    # --------------------------------------------------------
    # Natural time with period
    #
    # Examples:
    #   7 in the evening -> 19:00
    #   7 evening        -> 19:00
    #   9 in the morning -> 09:00
    #   2 afternoon      -> 14:00
    #   10 tonight       -> 22:00
    # --------------------------------------------------------

    natural_time = re.search(
        r"\b(\d{1,2})(?::(\d{2}))?\s*(?:in\s+the\s+)?"
        r"(morning|afternoon|evening|tonight)\b",
        text,
        re.IGNORECASE,
    )

    if natural_time:
        hour = int(natural_time.group(1))
        minute = int(natural_time.group(2) or 0)
        period = natural_time.group(3).lower()

        if hour < 1 or hour > 12 or minute > 59:
            return None

        if period in ("afternoon", "evening", "tonight") and hour != 12:
            hour += 12

        return f"{hour:02d}:{minute:02d}"

    # --------------------------------------------------------
    # AM / PM
    #
    # Examples:
    #   9 AM
    #   09:30 AM
    #   7 PM
    #   7.30 p.m.
    # --------------------------------------------------------

    match = re.search(
        r"\b(\d{1,2})(?:(?::|\.)(\d{2}))?\s*"
        r"(a\.?\s*m\.?|p\.?\s*m\.?)\b",
        text,
        re.IGNORECASE
    )

    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = re.sub(
            r"\s+|\.",
            "",
            match.group(3)
        ).lower()

        if hour < 1 or hour > 12 or minute > 59:
            return None

        if meridiem == "pm" and hour != 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0

        return f"{hour:02d}:{minute:02d}"

    # --------------------------------------------------------
    # 24-hour time
    #
    # Examples:
    #   18:00
    #   9:30
    #   23:15
    # --------------------------------------------------------

    match = re.search(
        r"\b([01]?\d|2[0-3]):([0-5]\d)\b",
        text
    )

    if match:
        return f"{int(match.group(1)):02d}:{match.group(2)}"

    return None
def _parse_duration(text):
    if re.search(r"\b(?:one|1)\s+and\s+(?:a\s+)?half\s+hours?\b", text, re.IGNORECASE):
        return 90

    if re.search(r"\b(?:an?|one)\s+hours?\b", text, re.IGNORECASE):
        return 60

    match = re.search(
        r"\b(\d+)\s*(?:minutes?|mins?)\b",
        text,
        re.IGNORECASE
    )

    if match:
        return int(match.group(1))

    match = re.search(
        r"\b(one|two|three|four|five|six)\s*(?:hours?|hrs?)\b",
        text,
        re.IGNORECASE
    )

    if match:
        values = {
            "one": 60,
            "two": 120,
            "three": 180,
            "four": 240,
            "five": 300,
            "six": 360
        }
        return values[match.group(1).lower()]

    match = re.search(
        r"\b(\d+(?:\.5)?)\s*(?:hours?|hrs?)\b",
        text,
        re.IGNORECASE
    )
    if match:
        return int(float(match.group(1)) * 60)

    return None


def _parse_phone(text):
    lowered = text.lower()

    # ---------------------------------------------------------
    # PHONE / MOBILE CONTEXT
    #
    # Whisper can produce phone numbers in many forms:
    #
    #   9876543210
    #   987-654-3210
    #   9 8 7 6 5 4 3 2 1 0
    #   9-8-765-4-3-210
    #   987, 654, 3210
    #   9.8.7.6.5.4.3.2.1.0
    #
    # We only use aggressive digit collapsing when the text
    # explicitly indicates that the following value is a
    # phone/mobile/contact/registered number.
    # ---------------------------------------------------------

    phone_marker = re.search(
        r"\b(?:phone|mobile|mob|contact|registered)\b",
        lowered,
    )

    # ---------------------------------------------------------
    # 1. Standard 10-digit phone numbers
    #
    # Examples:
    #   9876543210
    #   987-654-3210
    #   987 654 3210
    #   987.654.3210
    #   +91 9876543210
    #   +91-987-654-3210
    # ---------------------------------------------------------

    standard_patterns = [
        r"(?<!\d)(?:\+?91[\s.-]*)?([6-9]\d{2}[\s.,-]?\d{3}[\s.,-]?\d{4})(?!\d)",
        r"(?<!\d)([6-9]\d{9})(?!\d)",
    ]

    for pattern in standard_patterns:
        match = re.search(pattern, text)

        if match:
            digits = re.sub(r"\D", "", match.group(1))

            if len(digits) == 10 and digits[0] in "6789":
                return digits

    # ---------------------------------------------------------
    # 2. Phone number split into arbitrary digit groups
    #
    # Examples:
    #   9-8-765-4-3-210
    #   9 8 7 6 5 4 3 2 1 0
    #   987-65-43-210
    #   9.8.765.4.3.210
    #
    # IMPORTANT:
    # Only do this when a phone/mobile/contact/registered
    # marker exists. Otherwise dates, times and durations could
    # accidentally be interpreted as phone numbers.
    # ---------------------------------------------------------

    if phone_marker:
        marker_end = phone_marker.end()

        tail = text[marker_end:]

        # Look only at the first digit/separator sequence after
        # the phone marker. This prevents us from accidentally
        # combining the phone number with later booking details
        # such as "1 PM for 60 minutes".
        grouped_match = re.search(
            r"(?<!\d)([6-9](?:[\s.,-]*\d){9})(?!\d)",
            tail,
        )

        if grouped_match:
            digits = re.sub(
                r"\D",
                "",
                grouped_match.group(1),
            )

            if len(digits) == 10 and digits[0] in "6789":
                return digits

        # -----------------------------------------------------
        # 3. Numeric tokens
        #
        # Handles cases where Whisper separates groups in a way
        # that the grouped regex does not capture.
        #
        # Example:
        #   "987, 654, 3, 2, 1, 0"
        # -----------------------------------------------------

        numeric_match = re.search(
            r"(?<!\d)([6-9]\d{0,2}(?:[\s.,-]+\d{1,4}){1,8})(?!\d)",
            tail,
        )

        if numeric_match:
            digits = re.sub(
                r"\D",
                "",
                numeric_match.group(1),
            )

            if len(digits) == 10 and digits[0] in "6789":
                return digits

        # -----------------------------------------------------
        # 4. Spoken digits
        #
        # Example:
        #   "my phone number is nine eight seven six five..."
        # -----------------------------------------------------

        spoken_digits = {
            "zero": "0",
            "oh": "0",
            "one": "1",
            "two": "2",
            "three": "3",
            "four": "4",
            "five": "5",
            "six": "6",
            "seven": "7",
            "eight": "8",
            "nine": "9",
        }

        words = re.findall(
            r"\b(?:zero|oh|one|two|three|four|five|six|seven|"
            r"eight|nine)\b",
            tail.lower(),
        )

        spoken = "".join(
            spoken_digits[word]
            for word in words
        )

        if len(spoken) == 10 and spoken[0] in "6789":
            return spoken

    return None
def _parse_customer_name(text):
    pattern = (
        r"(?:customer\s+name|my\s+name|name)\s*(?:is|:|=|-)?\s*"
        r"([A-Za-z][A-Za-z .'-]*?)(?=\s*,|\s+\b(?:tennis|badminton|football|on|at|for|phone|ph|booking|book|date|time)\b|$)"
    )
    match = re.search(pattern, text, re.IGNORECASE)

    if not match:
        return None

    value = " ".join(match.group(1).strip().split())
    if value.lower().startswith("is "):
        value = value[3:].strip()
    value = value.rstrip(" .,!?:;")
    return value


def _parse_booking_id(text):
    match = re.search(r"\bBKG[-A-Z0-9]+\b", text, re.IGNORECASE)
    return match.group(0) if match else None


def _parse_equipment(text):
    match = re.search(r"\bEQ-[A-Z0-9]+\b", text, re.IGNORECASE)
    if match:
        return match.group(0).upper()

    lowered = text.lower()
    aliases = {
        "football": "EQ-FB",
        "football ball": "EQ-FB",
        "badminton racket": "EQ-BR",
        "shuttlecock": "EQ-SC",
        "tennis racket": "EQ-TR",
        "tennis balls": "EQ-TB",
        "tennis ball": "EQ-TB",
    }

    for alias, equipment_id in aliases.items():
        if alias in lowered:
            return equipment_id

    return None


def _has_equipment_request(text):
    return bool(re.search(
        r"\b(?:equipment|rackets?|shuttlecocks?|tennis\s+balls?|"
        r"football\s+ball)\b",
        text,
        re.IGNORECASE,
    ))


def _parse_quantity(text):
    if re.search(
        r"\b(?:a|an|one)\s+can\s+of\s+tennis\s+balls?\b",
        text,
        re.IGNORECASE,
    ):
        return 1

    equipment_quantity = re.search(
        r"\b(\d+)\s+(?:tennis\s+balls?|footballs?|rackets?|"
        r"shuttlecocks?|equipment\s+items?)\b",
        text,
        re.IGNORECASE,
    )
    if equipment_quantity:
        return int(equipment_quantity.group(1))

    match = re.search(r"\b(\d+)\b", text)
    return int(match.group(1)) if match else None


def _is_informational_question(text):
    lowered = text.lower().strip()

    if any(term in lowered for term in (
        "available", "availability", "free", "open slot"
    )):
        return False

    if re.match(
        r"^(book|reserve|cancel|reschedule|rent|join|add)\b",
        lowered
    ):
        return False

    if re.search(
        r"\b(?:can|could|would)\s+you\s+(?:book|reserve|cancel|reschedule|rent)\b",
        lowered
    ):
        return False

    return bool(re.search(
        r"\b(what|how|does|do|are|is|can|will|when|which|where|who|why|tell\s+me|explain)\b",
        lowered
    ))


def _split_questions(text):
    cleaned = re.sub(r"\s+", " ", text).strip()

    if not cleaned:
        return []

    split_markers = r"\?\s*|\s*;\s*|\s*(?:,\s*|\s+and\s+)(?=(?:opening|football|membership|waitlist|cancellation|pricing|payment|equipment|hours|benefits|policy|charges|cost|discount|rescheduling|rules))"
    questions = [
        question.strip()
        for question in re.split(split_markers, cleaned)
        if question.strip()
    ]

    if len(questions) > 1:
        return questions

    if re.search(r"\b(?:opening|football|membership|waitlist|cancellation|pricing|payment|equipment|hours|benefits|policy|charges|cost|discount)\b", cleaned, re.IGNORECASE):
        return [cleaned]

    return questions or [cleaned]


def _detect_intent(text, previous_intent=None):
    lowered = text.lower().strip()
    has_booking_id = bool(_parse_booking_id(text))

    # ---------------------------------------------------------
    # OUT OF DOMAIN
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "fifa",
        "weather",
        "stock price",
        "politics",
        "president"
    )):
        return "out_of_domain"

    if "cricket" in lowered and any(word in lowered for word in (
        "book",
        "reserve",
        "club",
        "court",
        "turf"
    )):
        return "out_of_domain"

    # ---------------------------------------------------------
    # EXPLICIT CANCELLATION
    # ---------------------------------------------------------
    if re.search(
        r"\b(?:don't|do not|dont)\s+want\s+(?:that|my)?\s*booking\b|"
        r"\bno\s+longer\s+need\s+(?:that|my)?\s*booking\b",
        lowered
    ):
        return "cancel_booking"

    # ---------------------------------------------------------
    # BOOKING STATUS
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "booking status",
        "check bkg",
        "status of bkg"
    )):
        return "booking_status"

    if has_booking_id and any(word in lowered for word in (
        "status",
        "track",
        "check",
        "confirmed",
        "details"
    )):
        return "booking_status"

    # ---------------------------------------------------------
    # BOOKING HISTORY
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "my bookings",
        "booking history",
        "show my bookings"
    )):
        return "booking_history"

    # ---------------------------------------------------------
    # HOW-TO BOOK / BOOKING PROCESS
    #
    # These are informational questions, not booking requests.
    # ---------------------------------------------------------
    if re.search(
        r"\bhow\s+(?:do\s+i|can\s+i|to)\s+"
        r"(?:book|reserve)\b"
        r"|\bbooking\s+process\b",
        lowered
    ):
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # MEMBERSHIP + EQUIPMENT INFORMATION
    #
    # Example:
    # "Does membership discount apply to equipment?"
    #
    # This is informational, not membership status.
    # ---------------------------------------------------------
    is_membership_equipment_information = (
        any(
            term in lowered
            for term in (
                "membership",
                "member",
            )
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
                "apply",
            )
        )
    )

    if is_membership_equipment_information:
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # GENERAL MEMBERSHIP INFORMATION
    # ---------------------------------------------------------
    membership_information_question = (
        any(
            term in lowered
            for term in (
                "membership benefits",
                "membership benefit",
                "member benefits",
                "membership discount",
                "member discount",
                "membership pricing",
                "membership policy",
                "membership rules",
                "what does membership",
                "what are the membership",
                "what do members get",
                "what benefits do members",
            )
        )
    )

    if membership_information_question:
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # MEMBERSHIP OPERATION
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "membership",
        "member status",
        "am i a member"
    )):
        return "membership"

    # ---------------------------------------------------------
    # WAITLIST ALLOCATION
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "allocate waitlist",
        "release the slot",
        "offer the slot"
    )):
        return "waitlist_allocate"

    # ---------------------------------------------------------
    # WAITLIST INFORMATION
    #
    # Policy/information questions must not become
    # waitlist registration requests.
    # ---------------------------------------------------------
    is_waitlist_information = (
        (
            "waitlist" in lowered
            or "waiting list" in lowered
        )
        and any(
            term in lowered
            for term in (
                "policy",
                "policies",
                "rule",
                "rules",
                "priority",
                "how does",
                "what is",
                "what are",
                "tell me",
                "about",
                "information",
            )
        )
    )

    if is_waitlist_information:
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # WAITLIST STATUS
    # ---------------------------------------------------------
    if "waitlist" in lowered and any(word in lowered for word in (
        "status",
        "check",
        "position"
    )):
        return "waitlist_status"

    # ---------------------------------------------------------
    # WAITLIST REGISTRATION
    # ---------------------------------------------------------
    if "waitlist" in lowered or "waiting list" in lowered:
        return "waitlist_register"

    # ---------------------------------------------------------
    # AVAILABILITY
    # ---------------------------------------------------------
    if (
        re.search(
            r"\bwhen\b.*\bavailable\b",
            lowered
        )
        and _parse_resource(text)
    ):
        return "availability"

    if (
        re.search(
            r"\b(?:available|availability)\b",
            lowered
        )
        and re.search(
            r"\b(?:resource|resources|rsources|facility|facilities|"
            r"court|courts|turf|turfs)\b",
            lowered
        )
        and not _parse_date(text)
        and not _parse_time(text)
        and not _parse_duration(text)
    ):
        return INFORMATIONAL_INTENT

    if any(word in lowered for word in (
        "available",
        "availability",
        "free",
        "open slot"
    )):
        return "availability"

    # ---------------------------------------------------------
    # EQUIPMENT REQUESTS
    # ---------------------------------------------------------
    if _has_equipment_request(text):
        is_price_question = bool(re.search(
            r"\b(?:can\s+i|how\s+much|what(?:'s|\s+is)\s+the\s+price|"
            r"what\s+equipment|charges?|cost)\b",
            lowered,
        ))

        has_transaction_details = bool(
            _parse_phone(text)
            or _parse_booking_id(text)
            or (_parse_date(text) and _parse_time(text))
        )

        if is_price_question:
            return INFORMATIONAL_INTENT

        if has_transaction_details:
            return "rent_equipment"

        if _is_informational_question(text):
            return INFORMATIONAL_INTENT

        return "rent_equipment"

    # ---------------------------------------------------------
    # BOOKING-RULE / MINIMUM-DURATION QUESTIONS
    # ---------------------------------------------------------
    if (
        re.search(
            r"\b(?:why\s+(?:can|can't|cannot|cant)|"
            r"minimum\s+duration|minimum\s+booking|how\s+long)\b",
            lowered
        )
        and re.search(
            r"\b(?:book|booking|duration|minutes?|hours?|"
            r"multipurpose|room)\b",
            lowered
        )
    ):
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # SPECIFIC PRICE CALCULATION
    # ---------------------------------------------------------
    if (
        (_parse_resource(text) or _parse_resource_type(text))
        and _parse_date(text)
        and _parse_time(text)
        and _parse_duration(text)
        and any(word in lowered for word in (
            "how much",
            "cost",
            "price",
            "pricing",
            "charges"
        ))
    ):
        return "calculate_price"

    # ---------------------------------------------------------
    # PRICING INFORMATION QUESTION
    # ---------------------------------------------------------
    if (
        any(word in lowered for word in (
            "how much",
            "cost",
            "price",
            "pricing",
            "charges"
        ))
        and not (
            (_parse_resource(text) or _parse_resource_type(text))
            and _parse_date(text)
            and _parse_time(text)
            and _parse_duration(text)
        )
    ):
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # EXPLICIT BOOKING REQUEST
    #
    # IMPORTANT:
    # This MUST happen before the general informational fallback.
    #
    # We already handled "how to book" above, so a message such
    # as "Book BC1..." is a real booking request.
    # ---------------------------------------------------------
    if re.search(
        r"\b(?:book|reserve|schedule|arrange)\b|"
        r"\bmake\s+a\s+booking\b",
        lowered
    ):
        return "book_slot"

    # ---------------------------------------------------------
    # NATURAL BOOKING REQUEST
    # ---------------------------------------------------------
    if (
        re.search(
            r"\b(?:want|need|looking\s+for)\b",
            lowered,
        )
        and (
            _parse_resource(lowered)
            or _parse_resource_type(lowered)
        )
        and (
            _parse_time(lowered)
            or _parse_duration(lowered)
            or _parse_date(lowered)
        )
    ):
        return "book_slot"

    # ---------------------------------------------------------
    # CANCELLATION
    # ---------------------------------------------------------
    if re.search(
        r"\b(cancel|cancellation)\b",
        lowered
    ) and (
        re.search(r"\b(?:my\s+)?booking\b", lowered)
        or has_booking_id
    ):
        return "cancel_booking"

    # ---------------------------------------------------------
    # RESCHEDULE
    # ---------------------------------------------------------
    if re.search(
        r"\b(?:reschedule|move|change)\b",
        lowered
    ) and (
        re.search(r"\bbooking\b", lowered)
        or has_booking_id
        or "move it" in lowered
        or re.search(r"\breschedule\b", lowered)
    ):
        return "reschedule_booking"

    # ---------------------------------------------------------
    # CONTINUATION OF PREVIOUS OPERATION
    #
    # IMPORTANT:
    # This must happen before the general informational fallback.
    #
    # Example:
    # Previous intent = book_slot
    # Current message = "My mobile number is 9876543210."
    #
    # The current message is not a question, but it is supplying
    # a missing field for the pending booking.
    # ---------------------------------------------------------
    if previous_intent and any((
        _parse_phone(text),
        _parse_customer_name(text),
        _parse_resource(text),
        _parse_resource_type(text),
        _parse_date(text),
        _parse_time(text),
        _parse_duration(text),
        _parse_booking_id(text),
    )):
        return previous_intent

    # ---------------------------------------------------------
    # EQUIPMENT RENTAL
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "rent",
        "rental",
        "racket",
        "shuttlecock",
        "tennis ball"
    )):
        return "rent_equipment"

    # ---------------------------------------------------------
    # GENERAL INFORMATIONAL QUESTION
    #
    # This is now the fallback for genuine information questions.
    #
    # It comes AFTER explicit booking and continuation detection.
    # ---------------------------------------------------------
    if _is_informational_question(text):
        return INFORMATIONAL_INTENT

    # ---------------------------------------------------------
    # COMPLETE BOOKING REQUEST WITH CONTACT DETAILS
    # ---------------------------------------------------------
    if (
        _parse_resource(text)
        and _parse_date(text)
        and _parse_time(text)
        and _parse_duration(text)
        and any(word in lowered for word in (
            "phone",
            "ph num",
            "name",
            "booking",
            "reserve",
            "slot"
        ))
    ):
        return "book_slot"

    # ---------------------------------------------------------
    # NATURAL LANGUAGE BOOKING REQUEST
    # ---------------------------------------------------------
    if (
        (_parse_resource(text) or _parse_resource_type(text))
        and _parse_date(text)
        and _parse_time(text)
        and _parse_duration(text)
        and re.search(
            r"\b(?:i\s+(?:need|want|would like)|looking for|"
            r"want to play|planning to play|need a place)\b",
            lowered,
        )
    ):
        return "book_slot"

    # ---------------------------------------------------------
    # KEEP PREVIOUS INTENT IF AVAILABLE
    # ---------------------------------------------------------
    if previous_intent:
        return previous_intent

    # ---------------------------------------------------------
    # KNOWLEDGE BASE FALLBACK
    # ---------------------------------------------------------
    if any(word in lowered for word in (
        "policy",
        "required",
        "hours",
        "discount",
        "deposit",
        "payment"
    )):
        return "knowledge_base"

    # ---------------------------------------------------------
    # BOOKING ID FALLBACK
    # ---------------------------------------------------------
    if has_booking_id:
        return "booking_status"

    return "out_of_domain"

def _extract_entities(text, intent, today=None):
    entities = {}
    resource_id = _parse_resource(text)
    resource_type = _parse_resource_type(text)
    booking_date = _parse_date(text, today=today)
    start_time = _parse_time(text)
    duration = _parse_duration(text)
    phone = _parse_phone(text)
    booking_id = _parse_booking_id(text)
    equipment_id = _parse_equipment(text)
    customer_name = _parse_customer_name(text)

    if resource_id:
        entities["resource_id"] = resource_id
    if resource_type:
        entities["resource_type"] = resource_type
        if (
            intent == "book_slot"
            and not resource_id
            and resource_type in DEFAULT_RESOURCE_BY_TYPE
        ):
            entities["resource_id"] = DEFAULT_RESOURCE_BY_TYPE[resource_type]
    if booking_date:
        entities["booking_date"] = booking_date
    if start_time:
        entities["start_time"] = start_time
    if duration:
        entities["duration_minutes"] = duration
    if phone:
        entities["customer_phone"] = phone
    if booking_id:
        entities["booking_id"] = booking_id
    if equipment_id:
        entities["equipment_id"] = equipment_id
    if customer_name:
        entities["customer_name"] = customer_name

    if intent == "reschedule_booking":
        if booking_date:
            entities["new_date"] = entities.pop("booking_date")
        if start_time:
            entities["new_start_time"] = entities.pop("start_time")

    if intent in ("rent_equipment", INFORMATIONAL_INTENT):
        quantity = _parse_quantity(text)
        if quantity and equipment_id:
            entities["quantity"] = quantity

    if intent == "membership":
        if phone:
            entities["customer_phone"] = phone

    lowered_text = text.lower()
    explicit_non_member = any(phrase in lowered_text for phrase in (
        "not a member",
        "non-member",
        "non member",
        "without membership",
        "no membership"
    ))
    if "member" in lowered_text and not explicit_non_member:
        entities["membership_claim"] = True

    return entities


def _merge_entities(previous, current):
    merged = previous.copy()
    for key, value in current.items():
        if value is None:
            continue
        if isinstance(value, str) and value.strip() == "":
            continue
        merged[key] = value
    return merged


def _merge_related_context(state, intent, text, current_entities):
    if state is None or intent not in ("availability", "book_slot"):
        return current_entities

    related_intents = {"availability", "book_slot"}
    if state.intent not in related_intents:
        return current_entities

    lowered = text.lower()
    has_explicit_context = bool(re.search(
        r"\b(?:same|actually|instead|correct|change|make\s+it)\b",
        lowered
    ))
    if not has_explicit_context:
        return current_entities

    merged = current_entities.copy()
    previous = state.entities

    if (
        merged.get("booking_date") is None
        and re.search(r"\bsame\s+(?:date|day)\b", lowered)
    ):
        if previous.get("booking_date"):
            merged["booking_date"] = previous["booking_date"]

    if (
        merged.get("resource_id") is None
        and re.search(r"\bsame\s+(?:resource|court|turf)\b", lowered)
    ):
        if previous.get("resource_id"):
            merged["resource_id"] = previous["resource_id"]

    if (
        merged.get("duration_minutes") is None
        and re.search(r"\bsame\s+duration\b", lowered)
    ):
        if previous.get("duration_minutes"):
            merged["duration_minutes"] = previous["duration_minutes"]

    if (
        merged.get("customer_phone") is None
        and re.search(r"\bsame\s+customer\b", lowered)
    ):
        if previous.get("customer_phone"):
            merged["customer_phone"] = previous["customer_phone"]
        if previous.get("customer_name"):
            merged["customer_name"] = previous["customer_name"]

    return _merge_entities(previous, merged)


def _tool_arguments(intent, entities):
    if intent == "reschedule_booking":
        return {
            "booking_id": entities.get("booking_id"),
            "new_date": entities.get("new_date"),
            "new_start_time": entities.get("new_start_time"),
            "is_member": bool(entities.get("membership_claim"))
        }

    if intent == "book_slot":
        return {
            "customer_phone": entities.get("customer_phone"),
            "customer_name": entities.get("customer_name"),
            "resource_id": entities.get("resource_id"),
            "booking_date": entities.get("booking_date"),
            "start_time": entities.get("start_time"),
            "duration_minutes": entities.get("duration_minutes"),
            "is_member": bool(entities.get("membership_claim"))
        }

    if intent == "availability":
        return {
            "booking_date": entities.get("booking_date"),
            "start_time": entities.get("start_time"),
            "duration_minutes": entities.get("duration_minutes"),
            "resource_id": entities.get("resource_id"),
            "resource_type": entities.get("resource_type")
        }

    if intent == "calculate_price":
        return {
            "resource_id": entities.get("resource_id"),
            "booking_date": entities.get("booking_date"),
            "start_time": entities.get("start_time"),
            "duration_minutes": entities.get("duration_minutes"),
            "is_member": bool(entities.get("membership_claim"))
        }

    if intent == "booking_history":
        return {"phone": entities.get("customer_phone")}

    if intent == "membership":
        return {"phone": entities.get("customer_phone")}

    if intent == "rent_equipment":
        return {
            "booking_id": entities.get("booking_id"),
            "equipment_id": entities.get("equipment_id"),
            "quantity": entities.get("quantity")
        }

    if intent == "waitlist_register":
        return {
            "customer_phone": entities.get("customer_phone"),
            "resource_id": entities.get("resource_id"),
            "booking_date": entities.get("booking_date"),
            "start_time": entities.get("start_time"),
            "duration_minutes": entities.get(
                "duration_minutes",
                60
            )
        }

    if intent == "waitlist_status":
        return {
            "customer_phone": entities.get("customer_phone")
        }

    if intent == "waitlist_allocate":
        return {
            "resource_id": entities.get("resource_id"),
            "booking_date": entities.get("booking_date"),
            "start_time": entities.get("start_time")
        }

    if intent in ("cancel_booking", "booking_status"):
        return {"booking_id": entities.get("booking_id")}

    return entities.copy()


def plan_message(message, state=None, today=None):
    text = (message or "").strip()
    previous_intent = state.intent if state else None

    intent = _detect_intent(text, previous_intent)

    current_entities = _extract_entities(
        text,
        intent,
        today=today
    )

    # ---------------------------------------------------------
    # RESOLVE FACILITY-SPECIFIC FOLLOW-UP RESOURCE
    #
    # Example:
    #
    # Turn 1:
    #   "I want a badminton court..."
    #
    # State:
    #   resource_type = badminton
    #
    # Turn 2:
    #   "Tomorrow, court 2."
    #
    # The second message does not contain the word "badminton",
    # so _parse_resource() cannot determine that "court 2"
    # means BC2.
    #
    # Use the previous resource_type only when the current
    # message explicitly identifies a court number.
    # ---------------------------------------------------------
    if (
        state is not None
        and intent == "book_slot"
        and "resource_id" not in current_entities
    ):
        previous_resource_type = state.entities.get("resource_type")

        court_match = re.search(
            r"\bcourt\s*(?:number\s*)?(1|2)\b",
            text,
            re.IGNORECASE
        )

        if court_match:
            court_number = court_match.group(1)

            if previous_resource_type == "badminton":
                current_entities["resource_id"] = (
                    f"BC{court_number}"
                )

            elif previous_resource_type == "tennis":
                if court_number == "1":
                    current_entities["resource_id"] = "TC1"

    current_entities = _merge_related_context(
        state,
        intent,
        text,
        current_entities
    )

    logger.info(
        "planner extraction: message=%s intent=%s extracted_phone=%s extracted_name=%s",
        text,
        intent,
        current_entities.get("customer_phone"),
        current_entities.get("customer_name"),
    )

    can_merge_previous = (
        state is not None
        and (
            state.pending_operation == intent
            or (
                state.pending_operation in {"book_slot", "availability"}
                and intent in {"book_slot", "availability"}
            )
            or (
                intent == "reschedule_booking"
                and (
                    state.last_booking_id
                    or state.entities.get("booking_id")
                )
            )
        )
    )

    if can_merge_previous:
        entities = _merge_entities(
            state.entities,
            current_entities
        )

        if (
            current_entities.get("resource_type")
            and current_entities["resource_type"]
            != state.entities.get("resource_type")
            and "resource_id" not in current_entities
        ):
            # A new facility type replaces a previously selected court.
            entities.pop("resource_id", None)

        if state.last_booking_id and "booking_id" not in entities:
            entities["booking_id"] = state.last_booking_id

    elif (
        intent in {
            "cancel_booking",
            "booking_status",
            "reschedule_booking"
        }
        and state is not None
        and (
            state.last_booking_id
            or state.entities.get("booking_id")
        )
    ):
        entities = _merge_entities(
            state.entities,
            current_entities
        )

        entities["booking_id"] = (
            state.last_booking_id
            or entities.get("booking_id")
        )

    else:
        entities = current_entities

    if intent == "out_of_domain":
        return {
            "intent": intent,
            "tool": None,
            "entities": entities,
            "missing_fields": [],
            "status": "out_of_domain",
            "reason": "Request is outside turf-facility operations."
        }

    if intent == INFORMATIONAL_INTENT:
        questions = _split_questions(text)

        informational_entities = {
            "questions": questions,
            "question": text,
            "top_k": 3,
        }

        # Retain an item and quantity mentioned in an informational
        # equipment question so a later "book it" can refer to the
        # same item.
        for field in (
            "equipment_id",
            "quantity",
            "customer_name"
        ):
            if field in current_entities:
                informational_entities[field] = (
                    current_entities[field]
                )

        return {
            "intent": intent,
            "tool": "search_knowledge_base",
            "entities": informational_entities,
            "missing_fields": [],
            "status": "ready",
            "reason": "Request asks for facility information."
        }

    if intent == "knowledge_base":
        return {
            "intent": intent,
            "tool": "search_knowledge_base",
            "entities": {
                "question": text,
                "top_k": 3
            },
            "missing_fields": [],
            "status": "ready",
            "reason": "Question matches a knowledge-base topic."
        }

    required = REQUIRED_FIELDS.get(intent, [])

    missing_fields = [
        field
        for field in required
        if entities.get(field) in (None, "")
    ]

    return {
        "intent": intent,
        "tool": INTENT_TO_TOOL.get(intent),
        "entities": entities,
        "missing_fields": missing_fields,
        "status": (
            "missing_information"
            if missing_fields
            else "ready"
        ),
        "reason": (
            "Required fields are missing."
            if missing_fields
            else "Deterministic intent and required fields identified."
        )
    }


def missing_information_response(plan):
    missing_fields = plan.get("missing_fields", [])
    entities = plan.get("entities", {})

    if not missing_fields:
        return "I can help with that."

    labels = []

    for field in missing_fields:
        if field == "resource_id":
            resource_type = entities.get("resource_type")

            if resource_type == "badminton":
                labels.append("which badminton court you would like")
            elif resource_type == "football":
                labels.append("which football turf you would like")
            elif resource_type == "tennis":
                labels.append("which tennis court you would like")
            elif resource_type == "indoor":
                labels.append("which facility you would like")
            else:
                labels.append(FIELD_LABELS.get(field, field))
        else:
            labels.append(FIELD_LABELS.get(field, field))

    if len(labels) == 1:
        label = labels[0]

        if label.startswith(("which ", "what ", "when ", "where ", "who ")):
            return f"I can help with that. Could you share {label}?"

        return f"I can help with that. Could you share the {label}?"

    formatted = ", ".join(
        label if label.startswith(("which ", "what ", "when ", "where ", "who "))
        else f"the {label}"
        for label in labels[:-1]
    )

    last_label = labels[-1]
    if last_label.startswith(("which ", "what ", "when ", "where ", "who ")):
        formatted += f", and {last_label}"
    else:
        formatted += f", and the {last_label}"

    return f"I can help with that. Could you share {formatted}?"



def planner_tool_arguments(plan):
    return _tool_arguments(
        plan["intent"],
        plan["entities"]
    )