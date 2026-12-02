from datetime import date, datetime

from backend.database.repositories.customer_repository import (
    CustomerRepository
)

from backend.database.repositories.membership_repository import (
    MembershipRepository
)


# ==========================================
# Validate Phone
# ==========================================

def _validate_phone(phone):

    if phone is None:
        raise ValueError("Phone number is required.")

    phone = str(phone).strip()

    if not phone:
        raise ValueError("Phone number is required.")

    if not phone.isdigit():
        raise ValueError(
            "Phone number must contain only digits."
        )

    if len(phone) != 10:
        raise ValueError(
            "Phone number must contain exactly 10 digits."
        )

    return phone


# ==========================================
# Validate Membership Date
# ==========================================

def _validate_date(value):

    if isinstance(value, date):
        return value

    try:
        return datetime.strptime(
            str(value),
            "%Y-%m-%d"
        ).date()

    except (ValueError, TypeError):
        raise ValueError(
            "Invalid date. Use YYYY-MM-DD format."
        )


# ==========================================
# Check Membership
# ==========================================

def check_membership(phone):

    """
    Check whether a customer currently has
    an active membership.

    Flow:

        Phone
          ↓
        Validate Phone
          ↓
        Find Customer
          ↓
        Find Active Membership
          ↓
        Active?
        YES / NO
          ↓
        Return Result
    """

    phone = _validate_phone(phone)

    # --------------------------------------
    # Find Customer
    # --------------------------------------

    customer = (
        CustomerRepository
        .get_customer_by_phone(phone)
    )

    if customer is None:

        return {
            "success": False,
            "status": "not found",
            "phone": phone,
            "is_member": False,
            "membership": None,
            "message": "Customer not found."
        }

    # --------------------------------------
    # Find Active Membership
    # --------------------------------------

    membership = (
        MembershipRepository
        .get_active_membership(
            customer.customer_id
        )
    )

    # --------------------------------------
    # No Active Membership
    # --------------------------------------

    if membership is None:

        return {
            "success": True,
            "status": "inactive",
            "customer_id": customer.customer_id,
            "name": customer.name,
            "phone": customer.phone,
            "is_member": False,
            "membership": None,
            "message": "Customer does not have an active membership."
        }

    # --------------------------------------
    # Active Membership
    # --------------------------------------

    return {
        "success": True,
        "status": "active",
        "customer_id": customer.customer_id,
        "name": customer.name,
        "phone": customer.phone,
        "is_member": True,
        "membership": {
            "membership_id": membership.membership_id,
            "membership_type": membership.membership_type,
            "start_date": membership.start_date.strftime(
                "%Y-%m-%d"
            ),
            "end_date": membership.end_date.strftime(
                "%Y-%m-%d"
            ),
            "active": membership.active
        },
        "discount_percentage": 15,
        "message": "Customer has an active membership."
    }


# ==========================================
# Get Membership
# ==========================================

def get_membership(phone):

    """
    Return the customer's latest membership.

    This function does not require the membership
    to currently be active.
    """

    phone = _validate_phone(phone)

    customer = (
        CustomerRepository
        .get_customer_by_phone(phone)
    )

    if customer is None:

        return {
            "success": False,
            "status": "not found",
            "phone": phone,
            "membership": None,
            "message": "Customer not found."
        }

    membership = (
        MembershipRepository
        .get_customer_membership(
            customer.customer_id
        )
    )

    if membership is None:

        return {
            "success": True,
            "status": "no membership",
            "customer_id": customer.customer_id,
            "name": customer.name,
            "phone": customer.phone,
            "membership": None,
            "message": "Customer has no membership."
        }

    today = date.today()

    is_currently_active = (
        membership.active
        and membership.start_date <= today
        and membership.end_date >= today
    )

    return {
        "success": True,
        "status": (
            "active"
            if is_currently_active
            else "inactive"
        ),
        "customer_id": customer.customer_id,
        "name": customer.name,
        "phone": customer.phone,
        "membership": {
            "membership_id": membership.membership_id,
            "membership_type": membership.membership_type,
            "start_date": membership.start_date.strftime(
                "%Y-%m-%d"
            ),
            "end_date": membership.end_date.strftime(
                "%Y-%m-%d"
            ),
            "active": membership.active
        },
        "is_member": is_currently_active,
        "message": (
            "Customer has an active membership."
            if is_currently_active
            else "Customer membership is not active."
        )
    }


# ==========================================
# Membership Discount
# ==========================================

def get_membership_discount(phone):

    """
    Return the membership discount applicable
    to a customer.

    Active member:
        15%

    Non-member:
        0%
    """

    result = check_membership(phone)

    if not result["success"]:

        return {
            "success": False,
            "discount_percentage": 0,
            "is_member": False,
            "message": result["message"]
        }

    if result["is_member"]:

        return {
            "success": True,
            "is_member": True,
            "discount_percentage": 15,
            "message": "15% membership discount applies."
        }

    return {
        "success": True,
        "is_member": False,
        "discount_percentage": 0,
        "message": "No membership discount applies."
    }