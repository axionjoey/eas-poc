import uuid
from datetime import datetime, timezone

from fastapi import Header, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session


async def get_session(
    x_session_id: str = Header(..., alias="X-Session-Id"),
    db: AsyncSession = Depends(get_db),
) -> Session:
    try:
        sid = uuid.UUID(x_session_id)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid session ID")

    result = await db.execute(select(Session).where(Session.id == sid))
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(status_code=401, detail="Session not found")
    if session.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    return session
