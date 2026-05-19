from __future__ import annotations
from typing import Optional
from pydantic import BaseModel


# ── Auth ──────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    server_url: str
    username: str
    password: str


class LoginResponse(BaseModel):
    session_id: str


# ── Contacts ──────────────────────────────────────────────────────────────────

class ContactBase(BaseModel):
    display_name: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(ContactBase):
    pass


class Contact(ContactBase):
    id: str  # Exchange server ID


# ── Calendar ──────────────────────────────────────────────────────────────────

class CalendarEventBase(BaseModel):
    subject: Optional[str] = None
    start: Optional[str] = None   # ISO 8601
    end: Optional[str] = None     # ISO 8601
    location: Optional[str] = None
    body: Optional[str] = None
    all_day: Optional[bool] = False


class CalendarEventCreate(CalendarEventBase):
    pass


class CalendarEventUpdate(CalendarEventBase):
    pass


class CalendarEvent(CalendarEventBase):
    id: str  # Exchange server ID
