from datetime import datetime

from peewee import (
    Model,
    CharField,
    IntegerField,
    DecimalField,
    DateField,
    TimeField,
    DateTimeField,
    ForeignKeyField,
    BooleanField
)

from backend.database.db import db


# ==========================================
# Base Model
# ==========================================

class BaseModel(Model):

    class Meta:
        database = db


# ==========================================
# Customer
# ==========================================

class Customer(BaseModel):

    customer_id = CharField(
        primary_key=True
    )

    name = CharField()

    phone = CharField(
        unique=True
    )

    class Meta:
        table_name = "customers"


# ==========================================
# Membership
# ==========================================

class Membership(BaseModel):

    membership_id = CharField(
        primary_key=True
    )

    customer = ForeignKeyField(
        Customer,
        backref="memberships",
        on_delete="CASCADE"
    )

    membership_type = CharField()

    start_date = DateField()

    end_date = DateField()

    active = BooleanField(
        default=True
    )

    class Meta:
        table_name = "memberships"


# ==========================================
# Resource
# ==========================================

class Resource(BaseModel):

    resource_id = CharField(
        primary_key=True
    )

    name = CharField()

    type = CharField()

    capacity = IntegerField()

    hourly_rate = DecimalField(
        max_digits=10,
        decimal_places=2
    )

    opening_hours = CharField()

    class Meta:
        table_name = "resources"


# ==========================================
# Booking
# ==========================================

class Booking(BaseModel):

    booking_id = CharField(
        primary_key=True
    )

    customer = ForeignKeyField(
        Customer,
        backref="bookings",
        on_delete="CASCADE"
    )

    resource = ForeignKeyField(
        Resource,
        backref="bookings",
        on_delete="CASCADE"
    )

    booking_date = DateField()

    start_time = TimeField()

    end_time = TimeField()

    status = CharField()

    total_price = DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # --------------------------------------
    # Rescheduling flag
    # --------------------------------------

    rescheduled = BooleanField(
        default=False
    )

    class Meta:
        table_name = "bookings"


# ==========================================
# Peak-Hour Waitlist
# ==========================================

class PeakHourWaitlist(BaseModel):

    waitlist_id = CharField(
        primary_key=True
    )

    customer = ForeignKeyField(
        Customer,
        backref="peak_hour_waitlist_entries",
        on_delete="CASCADE"
    )

    resource = ForeignKeyField(
        Resource,
        backref="peak_hour_waitlist_entries",
        on_delete="CASCADE"
    )

    booking_date = DateField()

    start_time = TimeField()

    duration_minutes = IntegerField()

    is_member = BooleanField(
        default=False
    )

    status = CharField(
        default="waiting"
    )

    created_at = DateTimeField(
        default=datetime.now
    )

    class Meta:
        table_name = "peak_hour_waitlist"


# ==========================================
# Equipment
# ==========================================

class Equipment(BaseModel):

    equipment_id = CharField(
        primary_key=True
    )

    name = CharField()

    type = CharField()

    quantity = IntegerField()

    rental_price = DecimalField(
        max_digits=10,
        decimal_places=2
    )

    refundable_deposit = DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    available = BooleanField(
        default=True
    )

    class Meta:
        table_name = "equipment"


# ==========================================
# Equipment Rental
# ==========================================

class EquipmentRental(BaseModel):

    rental_id = CharField(
        primary_key=True
    )

    booking = ForeignKeyField(
        Booking,
        backref="equipment_rentals",
        on_delete="CASCADE"
    )

    equipment = ForeignKeyField(
        Equipment,
        backref="rentals",
        on_delete="CASCADE"
    )

    quantity = IntegerField()

    rental_price = DecimalField(
        max_digits=10,
        decimal_places=2
    )

    refundable_deposit = DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    status = CharField(
        default="active"
    )

    class Meta:
        table_name = "equipment_rentals"