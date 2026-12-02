from datetime import date

from backend.database.models import Membership


class MembershipRepository:

    # ==========================================
    # Create Membership
    # ==========================================

    @staticmethod
    def create_membership(
        membership_id,
        customer_id,
        membership_type,
        start_date,
        end_date,
        active=True
    ):
        return Membership.create(
            membership_id=membership_id,
            customer=customer_id,
            membership_type=membership_type,
            start_date=start_date,
            end_date=end_date,
            active=active
        )

    # ==========================================
    # Get Membership by Customer
    # ==========================================

    @staticmethod
    def get_customer_membership(customer_id):

        return (
            Membership
            .select()
            .where(
                Membership.customer == customer_id
            )
            .order_by(
                Membership.end_date.desc()
            )
            .first()
        )

    # ==========================================
    # Get Active Membership
    # ==========================================

    @staticmethod
    def get_active_membership(customer_id):

        today = date.today()

        return (
            Membership
            .select()
            .where(
                (Membership.customer == customer_id)
                &
                (Membership.active == True)
                &
                (Membership.start_date <= today)
                &
                (Membership.end_date >= today)
            )
            .order_by(
                Membership.end_date.desc()
            )
            .first()
        )

    # ==========================================
    # Get Membership by ID
    # ==========================================

    @staticmethod
    def get_membership_by_id(membership_id):

        return (
            Membership
            .select()
            .where(
                Membership.membership_id == membership_id
            )
            .first()
        )

    # ==========================================
    # Update Membership
    # ==========================================

    @staticmethod
    def update_membership(
        membership_id,
        **fields
    ):

        allowed_fields = {
            "membership_type",
            "start_date",
            "end_date",
            "active"
        }

        update_data = {
            key: value
            for key, value in fields.items()
            if key in allowed_fields
        }

        if not update_data:
            return None

        updated = (
            Membership
            .update(update_data)
            .where(
                Membership.membership_id == membership_id
            )
            .execute()
        )

        return updated