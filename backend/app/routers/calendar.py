from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session
from app.schemas import CalendarEvent, CalendarEventCreate, CalendarEventUpdate
from app.dependencies import get_session
from app.eas.client import eas_request
from app.eas import xml_builder as xb
from app.eas.xml_parser import parse_sync_response

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


async def _sync_get(session: Session, db: AsyncSession) -> list[dict]:
    folder_id = session.calendar_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Calendar folder found for this session")

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_get(folder_id, "0"),
    )
    parsed = parse_sync_response(xml)
    new_key = parsed["sync_key"]

    if new_key == "0":
        return []

    xml2 = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_get(folder_id, new_key),
    )
    parsed2 = parse_sync_response(xml2)

    session.calendar_sync_key = parsed2["sync_key"]
    db.add(session)
    await db.commit()

    return parsed2["items"]


@router.get("", response_model=list[CalendarEvent])
async def list_events(
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    items = await _sync_get(session, db)
    return [CalendarEvent(**item) for item in items if item.get("id")]


@router.post("", response_model=CalendarEvent, status_code=201)
async def create_event(
    body: CalendarEventCreate,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    folder_id = session.calendar_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Calendar folder found for this session")

    if session.calendar_sync_key == "0":
        await _sync_get(session, db)
        await db.refresh(session)

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_add_event(folder_id, session.calendar_sync_key, body.model_dump()),
    )
    parsed = parse_sync_response(xml)
    session.calendar_sync_key = parsed["sync_key"]
    db.add(session)
    await db.commit()

    if parsed["added_server_ids"]:
        server_id = parsed["added_server_ids"][0]["server_id"]
    else:
        server_id = "unknown"

    return CalendarEvent(id=server_id, **body.model_dump())


@router.put("/{server_id}", response_model=CalendarEvent)
async def update_event(
    server_id: str,
    body: CalendarEventUpdate,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    folder_id = session.calendar_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Calendar folder found for this session")

    if session.calendar_sync_key == "0":
        await _sync_get(session, db)
        await db.refresh(session)

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_change_event(
            folder_id, session.calendar_sync_key, server_id, body.model_dump(exclude_none=True)
        ),
    )
    parsed = parse_sync_response(xml)
    session.calendar_sync_key = parsed["sync_key"]
    db.add(session)
    await db.commit()

    return CalendarEvent(id=server_id, **body.model_dump())


@router.delete("/{server_id}", status_code=204)
async def delete_event(
    server_id: str,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    folder_id = session.calendar_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Calendar folder found for this session")

    if session.calendar_sync_key == "0":
        await _sync_get(session, db)
        await db.refresh(session)

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_delete(folder_id, session.calendar_sync_key, server_id),
    )
    parsed = parse_sync_response(xml)
    session.calendar_sync_key = parsed["sync_key"]
    db.add(session)
    await db.commit()
