"""Request and response shapes. FastAPI validates against these and documents them."""
import datetime as dt
from typing import Annotated, Literal
from zoneinfo import available_timezones

from pydantic import (
    AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator,
)

Category = Literal["event", "task", "exam", "deadline", "other"]
Urgency = Literal["low", "medium", "high"]
ItemStatus = Literal["draft", "inbox", "scheduled", "done", "rejected"]

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Topic = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("Unknown timezone")
    return value


def _leads(value: list[int]) -> list[int]:
    if any(not 0 <= v <= 60 * 24 * 30 for v in value):
        raise ValueError("A reminder can be at most 30 days ahead")
    return sorted(set(value), reverse=True)


def _password(value: str) -> str:
    if len(value.encode()) > 72:
        raise ValueError("Password is too long (72 bytes at most)")
    return value


Timezone = Annotated[str, AfterValidator(_timezone)]
Leads = Annotated[list[int], Field(max_length=6), AfterValidator(_leads)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- account

class Register(BaseModel):
    email: EmailStr
    name: Name
    password: Annotated[str, Field(min_length=8, max_length=72), AfterValidator(_password)]
    timezone: Timezone = "UTC"


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class AccountUpdate(BaseModel):
    name: Name | None = None
    timezone: Timezone | None = None
    default_leads: Leads | None = None
    summary_enabled: bool | None = None
    summary_hour: int | None = Field(default=None, ge=0, le=23)


class UserOut(Out):
    id: int
    email: str
    name: str
    timezone: str
    default_leads: list[int]
    summary_enabled: bool
    summary_hour: int


# --- items

class ItemFields(BaseModel):
    title: Title
    category: Category = "other"
    urgency: Urgency = "medium"
    description: str = Field(default="", max_length=4000)
    location: str = Field(default="", max_length=200)
    date: dt.date | None = None
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    leads: Leads | None = Field(default=None, description="Minutes before the item. Null = account default")

    @model_validator(mode="after")
    def times_make_sense(self):
        if self.start_time and not self.date:
            raise ValueError("Pick a date before setting a time")
        if self.end_time and not self.start_time:
            raise ValueError("Set a start time before an end time")
        if self.end_time and self.end_time <= self.start_time:
            raise ValueError("The end time must be after the start time")
        return self


class ItemCreate(ItemFields):
    screenshot_id: int | None = None


class Snooze(BaseModel):
    minutes: int = Field(ge=1, le=60 * 24 * 14)


class PlanRequest(BaseModel):
    topics: list[Topic] = Field(default_factory=list, max_length=10)
    session_minutes: int = Field(default=60, ge=20, le=240)
    preferred_time: dt.time = dt.time(18, 0)


class ReminderOut(Out):
    id: int
    kind: str
    lead_minutes: int | None
    due_at: dt.datetime
    status: str


class ItemOut(Out):
    id: int
    screenshot_id: int | None
    exam_id: int | None
    category: str
    urgency: str
    status: str
    title: str
    description: str
    location: str
    date: dt.date | None
    start_time: dt.time | None
    end_time: dt.time | None
    starts_at: dt.datetime | None
    suggested_date: dt.date | None
    suggestion_reason: str
    reminders: list[ReminderOut]


class PlanOut(BaseModel):
    provider: str
    sessions: list[ItemOut]


# --- screenshots

class ScreenshotOut(Out):
    id: int
    original_name: str
    size_bytes: int
    status: str
    provider: str | None
    error: str | None
    created_at: dt.datetime
    items: list[ItemOut]


class Rejected(BaseModel):
    name: str
    reason: str


class UploadOut(BaseModel):
    accepted: list[ScreenshotOut]
    rejected: list[Rejected]


# --- notifications and summary

class NotificationOut(Out):
    id: int
    item_id: int | None
    kind: str
    title: str
    body: str
    read_at: dt.datetime | None
    created_at: dt.datetime


class NotificationList(BaseModel):
    unread: int
    notifications: list[NotificationOut]


class PushKeys(BaseModel):
    p256dh: str = Field(min_length=20, max_length=200)
    auth: str = Field(min_length=8, max_length=100)


class PushSubscribe(BaseModel):
    endpoint: str = Field(max_length=2000)
    keys: PushKeys


class PushUnsubscribe(BaseModel):
    endpoint: str = Field(max_length=2000)


class SummaryOut(Out):
    day: dt.date
    content: str
    provider: str
    created_at: dt.datetime
