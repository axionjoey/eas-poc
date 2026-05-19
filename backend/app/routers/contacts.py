from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session
from app.schemas import Contact, ContactCreate, ContactUpdate
from app.dependencies import get_session
from app.ews.client import ews_request
from app.ews import soap_builder as sb
from app.ews import soap_parser as sp

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


async def _ews(session: Session, body: str) -> str:
    try:
        return await ews_request(session.server_url, session.username, session.password, body)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"EWS error: {exc}")


@router.get("", response_model=list[Contact])
async def list_contacts(session: Session = Depends(get_session)):
    xml = await _ews(session, sb.find_contacts())
    try:
        items = sp.parse_find_contacts(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return [Contact(**item) for item in items]


@router.post("", response_model=Contact, status_code=201)
async def create_contact(
    body: ContactCreate,
    session: Session = Depends(get_session),
):
    xml = await _ews(session, sb.create_contact(body.model_dump()))
    try:
        server_id = sp.parse_create_contact(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return Contact(id=server_id, **body.model_dump())


@router.put("/{server_id}", response_model=Contact)
async def update_contact(
    server_id: str,
    body: ContactUpdate,
    session: Session = Depends(get_session),
):
    item_id, change_key = sp.split_server_id(server_id)

    if not change_key:
        ck_xml = await _ews(session, sb.get_item_change_key(item_id))
        try:
            change_key = sp.parse_get_change_key(ck_xml)
        except ValueError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    xml = await _ews(session, sb.update_contact(item_id, change_key, body.model_dump(exclude_none=True)))
    import xml.etree.ElementTree as ET
    try:
        sp._check_response_class(ET.fromstring(xml))
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return Contact(id=server_id, **body.model_dump())


@router.delete("/{server_id}", status_code=204)
async def delete_contact(
    server_id: str,
    session: Session = Depends(get_session),
):
    item_id, _ = sp.split_server_id(server_id)
    await _ews(session, sb.delete_item(item_id, is_calendar=False))
