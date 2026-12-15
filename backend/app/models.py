import datetime as dt

from sqlalchemy import (
    ARRAY, BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer,
    SmallInteger, String, Text, Time, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

CATEGORIES = ("event", "task", "exam", "deadline", "other", "study")
URGENCIES = ("low", "medium", "high")
ITEM_STATUSES = ("draft", "inbox", "scheduled", "done", "rejected")
SCREENSHOT_STATUSES = ("queued", "processing", "ready", "failed")


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def created_at():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(100))
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    default_leads: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=lambda: [1440, 60])
    summary_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    summary_hour: Mapped[int] = mapped_column(SmallInteger, default=8)
    created_at: Mapped[dt.datetime] = created_at()
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_users_email_lower"),
        CheckConstraint("summary_hour BETWEEN 0 AND 23", name="ck_users_summary_hour"),
    )


class Screenshot(Base):
    __tablename__ = "screenshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    file_path: Mapped[str] = mapped_column(String(255), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(20))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default="queued")
    provider: Mapped[str | None] = mapped_column(String(20))
    raw_ai: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = created_at()
    items: Mapped[list["Item"]] = relationship(
        back_populates="screenshot", passive_deletes=True, order_by="Item.id"
    )
    __table_args__ = (
        UniqueConstraint("user_id", "sha256", name="uq_screenshots_user_image"),
        CheckConstraint(one_of("status", SCREENSHOT_STATUSES), name="ck_screenshots_status"),
        CheckConstraint("mime IN ('image/png', 'image/jpeg')", name="ck_screenshots_mime"),
        Index("ix_screenshots_user_created", "user_id", "created_at"),
    )


class Item(Base):
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    screenshot_id: Mapped[int | None] = mapped_column(
        ForeignKey("screenshots.id", ondelete="CASCADE"), index=True
    )
    # Study sessions point at the exam they prepare for.
    exam_id: Mapped[int | None] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(10), default="other")
    urgency: Mapped[str] = mapped_column(String(6), default="medium")
    status: Mapped[str] = mapped_column(String(10), default="draft")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str] = mapped_column(String(200), default="")
    # What the user sees, in their own timezone ...
    date: Mapped[dt.date | None] = mapped_column(Date)
    start_time: Mapped[dt.time | None] = mapped_column(Time)
    end_time: Mapped[dt.time | None] = mapped_column(Time)
    # ... and the same moment in absolute time, for reminders and sorting.
    starts_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    suggested_date: Mapped[dt.date | None] = mapped_column(Date)
    suggestion_reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[dt.datetime] = created_at()
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    screenshot: Mapped[Screenshot | None] = relationship(back_populates="items")
    reminders: Mapped[list["Reminder"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", passive_deletes=True,
        order_by="Reminder.due_at",
    )
    __table_args__ = (
        CheckConstraint(one_of("category", CATEGORIES), name="ck_items_category"),
        CheckConstraint(one_of("urgency", URGENCIES), name="ck_items_urgency"),
        CheckConstraint(one_of("status", ITEM_STATUSES), name="ck_items_status"),
        CheckConstraint("length(trim(title)) > 0", name="ck_items_title"),
        CheckConstraint("status <> 'scheduled' OR date IS NOT NULL", name="ck_items_scheduled_date"),
        CheckConstraint("start_time IS NULL OR date IS NOT NULL", name="ck_items_time_needs_date"),
        CheckConstraint(
            "end_time IS NULL OR (start_time IS NOT NULL AND end_time > start_time)",
            name="ck_items_end_after_start",
        ),
        Index("ix_items_user_status_date", "user_id", "status", "date"),
    )


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(6), default="lead")
    lead_minutes: Mapped[int | None] = mapped_column(Integer)
    due_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(8), default="pending")
    sent_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    item: Mapped[Item] = relationship(back_populates="reminders")
    __table_args__ = (
        CheckConstraint("kind IN ('lead', 'snooze')", name="ck_reminders_kind"),
        CheckConstraint("status IN ('pending', 'sent', 'skipped')", name="ck_reminders_status"),
        # "What is due now?" only ever looks at pending rows.
        Index("ix_reminders_due", "due_at", postgresql_where=text("status = 'pending'")),
    )


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    item_id: Mapped[int | None] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"))
    # UNIQUE: the database itself refuses to send one reminder twice.
    reminder_id: Mapped[int | None] = mapped_column(
        ForeignKey("reminders.id", ondelete="SET NULL"), unique=True
    )
    kind: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(250))
    body: Mapped[str] = mapped_column(Text, default="")
    read_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = created_at()
    __table_args__ = (Index("ix_notifications_user_created", "user_id", "created_at"),)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(Text, unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[dt.datetime] = created_at()


class DailySummary(Base):
    __tablename__ = "daily_summaries"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    day: Mapped[dt.date] = mapped_column(Date)
    content: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[dt.datetime] = created_at()
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_summary_user_day"),)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    success: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[dt.datetime] = created_at()
    __table_args__ = (Index("ix_login_attempts_user_created", "user_id", "created_at"),)
