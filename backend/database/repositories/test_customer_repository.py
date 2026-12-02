from backend.database.repositories.customer_repository import (
    CustomerRepository
)


# ==========================================
# Test Find Customer By Phone
# ==========================================

customer = CustomerRepository.get_customer_by_phone(
    "9876543210"
)

print("\n--- Find Customer By Phone ---")

if customer:

    print("ID:", customer.customer_id)
    print("Name:", customer.name)
    print("Phone:", customer.phone)

else:

    print("Customer not found")


# ==========================================
# Test Find Customer By ID
# ==========================================

customer = CustomerRepository.get_customer_by_id(
    "CUST001"
)

print("\n--- Find Customer By ID ---")

if customer:

    print("ID:", customer.customer_id)
    print("Name:", customer.name)
    print("Phone:", customer.phone)

else:

    print("Customer not found")