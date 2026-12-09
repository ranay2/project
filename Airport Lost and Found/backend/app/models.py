from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, index=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    role = Column(String(30), nullable=False, default="Passenger")  # Passenger | Staff | Admin
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)


class LostReport(Base):
    __tablename__ = "lost_reports"

    id = Column(Integer, primary_key=True, index=True)
    case_reference = Column(String(40), unique=True, index=True, nullable=False)
    passenger_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    category = Column(String(100), index=True, nullable=False)
    color = Column(String(60), index=True, nullable=False)
    description = Column(Text, nullable=False)
    location = Column(String(120), index=True, nullable=False)
    lost_date = Column(String(30), nullable=False)
    photo_path = Column(String(255), nullable=True)
    status = Column(String(40), index=True, nullable=False, default="Reported")
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class StatusUpdate(Base):
    __tablename__ = "status_updates"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("lost_reports.id"), index=True, nullable=False)
    previous_status = Column(String(40), nullable=True)
    new_status = Column(String(40), nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    note = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class FoundItem(Base):
    __tablename__ = "found_items"

    id = Column(Integer, primary_key=True, index=True)
    registered_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    category = Column(String(100), index=True, nullable=False)
    color = Column(String(60), index=True, nullable=False)
    description = Column(Text, nullable=False)
    found_location = Column(String(120), index=True, nullable=False)
    found_date = Column(String(30), nullable=False)
    availability_status = Column(String(30), index=True, nullable=False, default="Available")  # Available | Reserved | Returned
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("lost_reports.id"), index=True, nullable=False)
    found_item_id = Column(Integer, ForeignKey("found_items.id"), index=True, nullable=False)
    similarity_score = Column(Float, nullable=False)
    claim_details = Column(Text, nullable=True)
    verification_outcome = Column(String(40), nullable=False, default="Suggested")  # Suggested | Claimed | Verified | Rejected
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class ItemReturn(Base):
    __tablename__ = "item_returns"

    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"), unique=True, nullable=False)
    found_item_id = Column(Integer, ForeignKey("found_items.id"), unique=True, nullable=False)
    staff_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    handover_timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(64), unique=True, nullable=False)
    case_id = Column(Integer, nullable=True)
    recipient_email = Column(String(160), nullable=False)
    event_type = Column(String(60), nullable=False)
    payload = Column(Text, nullable=False)
    delivery_status = Column(String(20), index=True, nullable=False, default="PENDING")  # PENDING | SENT | FAILED
    retry_count = Column(Integer, nullable=False, default=0)
    next_retry_time = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)