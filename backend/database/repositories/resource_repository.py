from backend.database.models import Resource


class ResourceRepository:

    # ==========================================
    # Get Resource By ID
    # ==========================================

    @staticmethod
    def get_resource_by_id(resource_id):

        return Resource.get_or_none(
            Resource.resource_id == resource_id
        )

    # ==========================================
    # Get All Resources
    # ==========================================

    @staticmethod
    def get_all_resources():

        return list(
            Resource.select()
        )

    # ==========================================
    # Get Resources By Type
    # ==========================================

    @staticmethod
    def get_resources_by_type(resource_type):

        return list(
            Resource.select().where(
                Resource.type == resource_type
            )
        )

    # ==========================================
    # Get Resource Opening Hours
    # ==========================================

    @staticmethod
    def get_resource_opening_hours(resource_id):

        resource = Resource.get_or_none(
            Resource.resource_id == resource_id
        )

        if resource is None:
            return None

        return resource.opening_hours