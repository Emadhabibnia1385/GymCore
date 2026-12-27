"""The platform's tables: who the coaches are, how their panels are reached, what they paid.

An **account** is whoever pays; a **workspace** is one panel with its own database. Today an
account has one, a coach's. A gym will be a workspace with several coaches in it, and an owner
of several gyms an account with several workspaces sharing one subscription.
"""

from __future__ import annotations

import enum
import secrets
from datetime import UTC, date, datetime

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

SCHEMA = "platform"


class PlatformBase(DeclarativeBase):
    metadata = MetaData(
        schema=SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        },
    )


def utcnow() -> datetime:
    """Kept without a zone, always UTC: SQLite has no other way."""
    return datetime.now(UTC).replace(tzinfo=None)


def _enum(kind: type[enum.StrEnum]) -> Enum:
    return Enum(kind, native_enum=False, length=20)


class WorkspaceState(enum.StrEnum):
    BUILDING = "BUILDING"  # its database is being made, or that failed (see `problem`)
    READY = "READY"
    SUSPENDED = "SUSPENDED"  # closed by the platform's owner; nothing is deleted


class PeriodKind(enum.StrEnum):
    TRIAL = "TRIAL"
    PAID = "PAID"
    GIFT = "GIFT"


class PaymentState(enum.StrEnum):
    WAITING = "WAITING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class OnlineState(enum.StrEnum):
    STARTED = "STARTED"  # sent to the bank
    PAID = "PAID"  # the gateway said so, and the days were added in the same transaction
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"  # no clear answer for a day; the owner was told


class Account(PlatformBase):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)
    warned: Mapped[str | None] = mapped_column(String(40))  # the last expiry notice sent
    # Signed up alone, not added by the owner.
    self_made: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    workspaces: Mapped[list[WorkspaceRow]] = relationship(
        back_populates="account", order_by="WorkspaceRow.id"
    )
    periods: Mapped[list[Period]] = relationship(
        back_populates="account", order_by="Period.ends_on"
    )


class WorkspaceRow(PlatformBase):
    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.accounts.id"), index=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    state: Mapped[WorkspaceState] = mapped_column(
        _enum(WorkspaceState), default=WorkspaceState.BUILDING
    )
    problem: Mapped[str | None] = mapped_column(Text)  # why building failed, or why suspended
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    account: Mapped[Account] = relationship(back_populates="workspaces")
    bots: Mapped[list[Bot]] = relationship(cascade="all, delete-orphan")
    domains: Mapped[list[Domain]] = relationship(cascade="all, delete-orphan")

    @property
    def schema_name(self) -> str:
        return f"ws_{self.id}"


class Bot(PlatformBase):
    """A coach's own bot. The token is sealed (core/secret_box.py) and never shown again."""

    __tablename__ = "bots"
    __table_args__ = (UniqueConstraint("workspace_id", "platform", name="uq_bots_one_each"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.workspaces.id"))
    platform: Mapped[str] = mapped_column(String(10))  # TELEGRAM | BALE
    token: Mapped[str] = mapped_column(Text)
    # Two panels listening with one token would take each other's messages.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    owner_ids: Mapped[str] = mapped_column(String(200), default="")  # the coach's own accounts
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Domain(PlatformBase):
    __tablename__ = "domains"

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.workspaces.id"), unique=True
    )
    host: Mapped[str] = mapped_column(String(253), unique=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)  # it leads here
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Plan(PlatformBase):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(String(300))
    price: Mapped[int] = mapped_column(BigInteger)  # Toman
    days: Mapped[int]
    athletes: Mapped[int | None]  # with a running course; None is no limit
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(PlatformBase):
    """What a coach says they paid. Decided once, and never changed or deleted after that."""

    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.accounts.id"), index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.plans.id"))
    # As they were when the coach paid: a later price change leaves them alone.
    title: Mapped[str] = mapped_column(String(80))
    amount: Mapped[int] = mapped_column(BigInteger)
    days: Mapped[int]
    athletes: Mapped[int | None]
    method: Mapped[str] = mapped_column(String(20))  # card | manual | a gateway's name
    reference: Mapped[str | None] = mapped_column(String(120), unique=True)
    receipt: Mapped[str | None] = mapped_column(String(80))  # a file name
    state: Mapped[PaymentState] = mapped_column(_enum(PaymentState), default=PaymentState.WAITING)
    reason: Mapped[str | None] = mapped_column(String(300))  # of a refusal
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)

    account: Mapped[Account] = relationship()


class OnlinePayment(PlatformBase):
    """One trip to the bank for a plan. It becomes a `Payment` only when the gateway confirms it."""

    __tablename__ = "online_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(
        String(64), unique=True, default=lambda: secrets.token_urlsafe(32)
    )
    account_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.accounts.id"), index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.workspaces.id"))
    plan_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.plans.id"))
    # The plan as it was when the coach left for the bank.
    title: Mapped[str] = mapped_column(String(80))
    amount: Mapped[int] = mapped_column(BigInteger)
    days: Mapped[int]
    athletes: Mapped[int | None]
    gateway: Mapped[str] = mapped_column(String(20))
    authority: Mapped[str | None] = mapped_column(String(80))
    state: Mapped[OnlineState] = mapped_column(
        _enum(OnlineState), default=OnlineState.STARTED, index=True
    )
    payment_id: Mapped[int | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.payments.id"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PhoneCode(PlatformBase):
    """A code sent by SMS to somebody signing up. Kept to count them, and never readable."""

    __tablename__ = "phone_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    tries: Mapped[int] = mapped_column(default=0)
    used: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Period(PlatformBase):
    """Days a coach may use the panel, only ever added. What is left is worked out from them."""

    __tablename__ = "periods"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.accounts.id"), index=True)
    # One payment gives one period, whatever is pressed twice.
    payment_id: Mapped[int | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.payments.id"), unique=True
    )
    kind: Mapped[PeriodKind] = mapped_column(_enum(PeriodKind))
    title: Mapped[str] = mapped_column(String(80))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)  # the last day, included
    athletes: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    account: Mapped[Account] = relationship(back_populates="periods")


class LeadStage(enum.StrEnum):
    """How far the owner is with somebody who has no panel yet. Once there is one, the
    subscription itself says where they stand."""

    NEW = "NEW"
    TALKING = "TALKING"
    LOST = "LOST"


class Lead(PlatformBase):
    """Everybody the platform is sold to: who ordered a panel, who only asked, who was added by
    the owner. What they wrote about their gym is kept here, apart from their panel."""

    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.accounts.id"), unique=True
    )
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(20), index=True)
    business: Mapped[str | None] = mapped_column(String(120))
    city: Mapped[str | None] = mapped_column(String(60))
    kind: Mapped[str | None] = mapped_column(String(20))  # leads.KINDS
    size: Mapped[str | None] = mapped_column(String(20))  # leads.SIZES
    source: Mapped[str] = mapped_column(String(20), default="OTHER")  # leads.SOURCES
    wants: Mapped[str | None] = mapped_column(Text)
    stage: Mapped[LeadStage] = mapped_column(_enum(LeadStage), default=LeadStage.NEW)
    lost_reason: Mapped[str | None] = mapped_column(String(300))
    follow_up_on: Mapped[date | None] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    account: Mapped[Account | None] = relationship()
    notes: Mapped[list[LeadNote]] = relationship(
        order_by="LeadNote.id.desc()", cascade="all, delete-orphan"
    )


class LeadNote(PlatformBase):
    __tablename__ = "lead_notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey(f"{SCHEMA}.leads.id"), index=True)
    actor: Mapped[str] = mapped_column(String(80))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Invite(PlatformBase):
    """A one-time link with which a coach picks their username and password."""

    __tablename__ = "invites"

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.workspaces.id"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)


class Event(PlatformBase):
    """What the owner, or a coach about their own panel, changed: who, when and why."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.accounts.id"), index=True
    )
    actor: Mapped[str] = mapped_column(String(80))
    text: Mapped[str] = mapped_column(String(400))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PlatformSetting(PlatformBase):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
