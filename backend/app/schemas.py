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


# ── Mail ──────────────────────────────────────────────────────────────────────

class MailFolder(BaseModel):
    id: str
    name: str
    total_count: int = 0
    unread_count: int = 0


class MailMessage(BaseModel):
    id: str
    subject: Optional[str] = None
    sender: Optional[str] = None
    received: Optional[str] = None
    is_read: bool = True


class FolderCreate(BaseModel):
    name: str


class MoveRequest(BaseModel):
    message_ids: list[str]
    folder_id: str


class SummarizeRequest(BaseModel):
    message_ids: Optional[list[str]] = None
    folder_id: Optional[str] = None
    group_by: str = "none"  # "none" | "sender"


class SummaryGroup(BaseModel):
    group: str
    summary: str


class SummarizeResponse(BaseModel):
    groups: list[SummaryGroup]


# ── Mail rules ────────────────────────────────────────────────────────────────

class RuleCreate(BaseModel):
    field: str
    pattern: str
    target_folder_id: str
    target_folder_name: str
    enabled: bool = True


class Rule(RuleCreate):
    id: str
    created_at: str


class MovedMessage(BaseModel):
    subject: Optional[str] = None
    sender: Optional[str] = None
    folder_name: str
    by_ai: bool = False


class RuleRunResult(BaseModel):
    scanned: int
    ai_moved: int
    moved: list[MovedMessage]


class MoveLogEntry(BaseModel):
    subject: Optional[str] = None
    sender: Optional[str] = None
    folder_name: str
    moved_at: str
    by_ai: bool = False
