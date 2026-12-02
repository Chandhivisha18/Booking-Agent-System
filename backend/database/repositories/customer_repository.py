import re

from backend.database.models import Customer


class CustomerRepository:

    # ==========================================
    # Find Customer By Phone
    # ==========================================

    @staticmethod
    def get_customer_by_phone(phone):
        if phone is None:
            return None

        normalized_phone = re.sub(r"\D+", "", str(phone))

        if len(normalized_phone) == 12 and normalized_phone.startswith("91"):
            normalized_phone = normalized_phone[2:]

        return Customer.get_or_none(
            Customer.phone == normalized_phone
        )

    # ==========================================
    # Find Customer By ID
    # ==========================================

    @staticmethod
    def get_customer_by_id(customer_id):

        return Customer.get_or_none(
            Customer.customer_id == customer_id
        )

    # ==========================================
    # Create Customer
    # ==========================================

    @staticmethod
    def create_customer(customer_id, name, phone):

        existing_customer = Customer.get_or_none(
            Customer.phone == phone
        )

        if existing_customer:
            return existing_customer

        return Customer.create(
            customer_id=customer_id,
            name=name,
            phone=phone
        )