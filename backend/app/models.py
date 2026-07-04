import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import String, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    server_url: Mapped[str] = mapped_column(String, nullable=False)
    username: Mapped[str] = mapped_column(String, nullable=False)
    password: Mapped[str] = mapped_column(String, nullable=False)
    contacts_folder_id: Mapped[str | None] = mapped_column(String, nullable=True)
    calendar_folder_id: Mapped[str | None] = mapped_column(String, nullable=True)
    contacts_sync_key: Mapped[str] = mapped_column(String, default="0")
    calendar_sync_key: Mapped[str] = mapped_column(String, default="0")
    policy_key: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc) + timedelta(hours=8),
    )


class MailRule(Base):
    """A field-match rule owned by (server_url, username) so it outlives sessions."""
    __tablename__ = "mail_rules"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    server_url: Mapped[str] = mapped_column(String, nullable=False)
    username: Mapped[str] = mapped_column(String, nullable=False)
    field: Mapped[str] = mapped_column(String, nullable=False)  # sender | sender_domain | subject
    pattern: Mapped[str] = mapped_column(String, nullable=False)
    target_folder_id: Mapped[str] = mapped_column(String, nullable=False)
    target_folder_name: Mapped[str] = mapped_column(String, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class RuleMoveLog(Base):
    """One row per message a rule moved (manual run or background poll)."""
    __tablename__ = "rule_move_log"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    server_url: Mapped[str] = mapped_column(String, nullable=False)
    username: Mapped[str] = mapped_column(String, nullable=False)
    subject: Mapped[str | None] = mapped_column(String, nullable=True)
    sender: Mapped[str | None] = mapped_column(String, nullable=True)
    folder_name: Mapped[str] = mapped_column(String, nullable=False)
    moved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )
