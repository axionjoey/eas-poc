import xml.etree.ElementTree as ET

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session
from app.schemas import CalendarEvent, CalendarEventCreate, CalendarEventUpdate
from app.dependencies import get_session
from app.ews.client import ews_request
from app.ews import soap_builder as sb
from app.ews import soap_parser as sp

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


async def _ews(session: Session, body: str) -> str:
    try:
        return await ews_request(session.server_url, session.username, session.password, body)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"EWS error: {exc}")


@router.get("", response_model=list[CalendarEvent])
async def list_events(session: Session = Depends(get_session)):
    xml = await _ews(session, sb.find_calendar_events())
    try:
        items = sp.parse_find_calendar(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return [CalendarEvent(**item) for item in items]


@router.post("", response_model=CalendarEvent, status_code=201)
async def create_event(
    body: CalendarEventCreate,
    session: Session = Depends(get_session),
):
    xml = await _ews(session, sb.create_calendar_event(body.model_dump()))
    try:
        server_id = sp.parse_create_calendar(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return CalendarEvent(id=server_id, **body.model_dump())


@router.put("/{server_id}", response_model=CalendarEvent)
async def update_event(
    server_id: str,
    body: CalendarEventUpdate,
    session: Session = Depends(get_session),
):
    item_id, change_key = sp.split_server_id(server_id)

    if not change_key:
        ck_xml = await _ews(session, sb.get_item_change_key(item_id))
        try:
            change_key = sp.parse_get_change_key(ck_xml)
        except ValueError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    xml = await _ews(session, sb.update_calendar_event(item_id, change_key, body.model_dump(exclude_none=True)))
    try:
        sp._check_response_class(ET.fromstring(xml))
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return CalendarEvent(id=server_id, **body.model_dump())


@router.delete("/{server_id}", status_code=204)
async def delete_event(
    server_id: str,
    session: Session = Depends(get_session),
):
    item_id, _ = sp.split_server_id(server_id)
    await _ews(session, sb.delete_item(item_id, is_calendar=True))
