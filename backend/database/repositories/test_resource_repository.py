from backend.database.repositories.resource_repository import (
    ResourceRepository
)


# ==========================================
# Test Get By ID
# ==========================================

resource = ResourceRepository.get_resource_by_id("FT1")

print("\n--- Get Resource By ID ---")

if resource:
    print("ID:", resource.resource_id)
    print("Name:", resource.name)
    print("Type:", resource.type)
    print("Capacity:", resource.capacity)
    print("Hourly Rate:", resource.hourly_rate)
else:
    print("Resource not found")


# ==========================================
# Test Get All Resources
# ==========================================

resources = ResourceRepository.get_all_resources()

print("\n--- All Resources ---")

for resource in resources:

    print(
        resource.resource_id,
        "|",
        resource.name,
        "|",
        resource.type
    )


# ==========================================
# Test Get By Type
# ==========================================

badminton_resources = (
    ResourceRepository.get_resources_by_type("badminton")
)

print("\n--- Badminton Resources ---")

for resource in badminton_resources:

    print(
        resource.resource_id,
        "|",
        resource.name
    )


# ==========================================
# Test Opening Hours
# ==========================================

opening_hours = (
    ResourceRepository.get_resource_opening_hours("FT1")
)

print("\n--- Opening Hours ---")

print("FT1:", opening_hours)