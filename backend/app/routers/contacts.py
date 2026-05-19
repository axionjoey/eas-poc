from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session
from app.schemas import Contact, ContactCreate, ContactUpdate
from app.dependencies import get_session
from app.eas.client import eas_request
from app.eas import xml_builder as xb
from app.eas.xml_parser import parse_sync_response

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


async def _sync_get(session: Session, db: AsyncSession) -> list[dict]:
    """Full sync — reset key to 0 then fetch all items."""
    folder_id = session.contacts_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Contacts folder found for this session")

    # Initial sync requires two round-trips: key=0 returns new sync key, then fetch items
    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_get(folder_id, "0"),
    )
    parsed = parse_sync_response(xml)
    new_key = parsed["sync_key"]

    if new_key == "0":
        return []

    # Second request with the real key fetches actual items
    xml2 = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_get(folder_id, new_key),
    )
    parsed2 = parse_sync_response(xml2)

    session.contacts_sync_key = parsed2["sync_key"]
    db.add(session)
    await db.commit()

    return parsed2["items"]


@router.get("", response_model=list[Contact])
async def list_contacts(
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    items = await _sync_get(session, db)
    return [Contact(**item) for item in items if item.get("id")]


@router.post("", response_model=Contact, status_code=201)
async def create_contact(
    body: ContactCreate,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    folder_id = session.contacts_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Contacts folder found for this session")

    # Ensure we have a valid sync key before writing
    if session.contacts_sync_key == "0":
        await _sync_get(session, db)
        await db.refresh(session)

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_add_contact(folder_id, session.contacts_sync_key, body.model_dump()),
    )
    parsed = parse_sync_response(xml)
    session.contacts_sync_key = parsed["sync_key"]
    db.add(session)
    await db.commit()

    if parsed["added_server_ids"]:
        server_id = parsed["added_server_ids"][0]["server_id"]
    else:
        server_id = "unknown"

    return Contact(id=server_id, **body.model_dump())


@router.put("/{server_id}", response_model=Contact)
async def update_contact(
    server_id: str,
    body: ContactUpdate,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    folder_id = session.contacts_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Contacts folder found for this session")

    if session.contacts_sync_key == "0":
        await _sync_get(session, db)
        await db.refresh(session)

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_change_contact(
            folder_id, session.contacts_sync_key, server_id, body.model_dump(exclude_none=True)
        ),
    )
    parsed = parse_sync_response(xml)
    session.contacts_sync_key = parsed["sync_key"]
    db.add(session)
    await db.commit()

    return Contact(id=server_id, **body.model_dump())


@router.delete("/{server_id}", status_code=204)
async def delete_contact(
    server_id: str,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    folder_id = session.contacts_folder_id
    if not folder_id:
        raise HTTPException(status_code=400, detail="No Contacts folder found for this session")

    if session.contacts_sync_key == "0":
        await _sync_get(session, db)
        await db.refresh(session)

    xml = await eas_request(
        session.server_url, session.username, session.password,
        "Sync", xb.sync_delete(folder_id, session.contacts_sync_key, server_id),
    )
    parsed = parse_sync_response(xml)
    session.contacts_sync_key = parsed["sync_key"]
    db.add(session)
    await db.commit()
