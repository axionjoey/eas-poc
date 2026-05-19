import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import String, DateTime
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
