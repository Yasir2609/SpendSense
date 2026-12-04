"""SQLAlchemy ORM models for expense claims and policy rules."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text

from app.core.constants import REVIEW_STATUS_PENDING
from app.database.connection import Base


def _utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Claim(Base):
    """Persisted expense claim record with flags and review metadata."""

    __tablename__ = "claims"

    claim_id = Column(String(50), primary_key=True, index=True)
    employee_id = Column(String(50), nullable=False, index=True)
    employee_name = Column(String(120), nullable=False)
    department = Column(String(80), nullable=False, index=True)
    claim_date = Column(String(20), nullable=False, index=True)
    category = Column(String(100), nullable=True, index=True)
    merchant = Column(String(150), nullable=False)
    description = Column(Text, nullable=False, default="")
    amount_inr = Column(Integer, nullable=False)
    payment_mode = Column(String(80), nullable=False)

    # Extra dynamic CSV columns stored as JSON text
    extra_data = Column(Text, nullable=False, default="{}")

    # AI suggestion (stored separately until reviewer accepts or edits)
    ai_suggested_category = Column(String(100), nullable=True)

    # Duplicate & policy flagging metadata
    is_duplicate = Column(Boolean, nullable=False, default=False)
    duplicate_of = Column(String(50), nullable=True)
    policy_flags = Column(Text, nullable=False, default="[]")

    # Persistent Finance Reviewer workflow state
    review_status = Column(
        String(30),
        nullable=False,
        default=REVIEW_STATUS_PENDING,
        index=True,
    )
    reviewer_comment = Column(Text, nullable=False, default="")

    created_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )


class PolicyRule(Base):
    """Persisted policy limit rule loaded from expense_policy.csv."""

    __tablename__ = "policy_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(100), nullable=False, index=True)
    rule = Column(String(255), nullable=False)
    limit_inr = Column(Integer, nullable=True)
    extra_data = Column(Text, nullable=False, default="{}")
