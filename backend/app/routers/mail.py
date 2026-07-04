from fastapi import APIRouter, Depends, HTTPException

from app.models import Session
from app.schemas import (
    MailFolder,
    MailMessage,
    FolderCreate,
    MoveRequest,
    SummarizeRequest,
    SummarizeResponse,
    SummaryGroup,
)
from app.dependencies import get_session
from app.ews.client import ews_request
from app.ews import soap_builder as sb
from app.ews import soap_parser as sp
from app.ai import summarize_messages

router = APIRouter(prefix="/api/mail", tags=["mail"])

_MAX_SUMMARIZE_MESSAGES = 50


async def _ews(session: Session, body: str) -> str:
    try:
        return await ews_request(session.server_url, session.username, session.password, body)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"EWS error: {exc}")


@router.get("/folders", response_model=list[MailFolder])
async def list_folders(session: Session = Depends(get_session)):
    xml = await _ews(session, sb.find_mail_folders())
    try:
        folders = sp.parse_find_folders(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return [MailFolder(**f) for f in folders]


@router.post("/folders", response_model=MailFolder, status_code=201)
async def create_folder(body: FolderCreate, session: Session = Depends(get_session)):
    xml = await _ews(session, sb.create_mail_folder(body.name, parent_folder_id="inbox"))
    try:
        folder_id = sp.parse_create_folder(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return MailFolder(id=folder_id, name=body.name, total_count=0, unread_count=0)


@router.get("/messages", response_model=list[MailMessage])
async def list_messages(
    folder_id: str = "inbox",
    limit: int = 100,
    session: Session = Depends(get_session),
):
    if not (1 <= limit <= 500):
        raise HTTPException(status_code=422, detail="limit must be between 1 and 500")
    xml = await _ews(session, sb.find_messages(folder_id, max_entries=limit))
    try:
        messages = sp.parse_find_messages(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return [MailMessage(**m) for m in messages]


@router.post("/move", status_code=204)
async def move_messages(body: MoveRequest, session: Session = Depends(get_session)):
    xml = await _ews(session, sb.move_items(body.message_ids, body.folder_id))
    try:
        sp.parse_move_items(xml)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


async def _fetch_bodies(session: Session, message_ids: list[str]) -> list[dict]:
    messages = []
    for item_id in message_ids[:_MAX_SUMMARIZE_MESSAGES]:
        xml = await _ews(session, sb.get_message(item_id))
        try:
            messages.append(sp.parse_get_message(xml))
        except ValueError as exc:
            raise HTTPException(status_code=502, detail=str(exc))
    return messages


@router.post("/summarize", response_model=SummarizeResponse)
async def summarize(body: SummarizeRequest, session: Session = Depends(get_session)):
    if body.message_ids:
        target_ids = body.message_ids
        default_context = "selected messages"
    elif body.folder_id:
        xml = await _ews(session, sb.find_messages(body.folder_id, max_entries=50))
        try:
            found = sp.parse_find_messages(xml)
        except ValueError as exc:
            raise HTTPException(status_code=502, detail=str(exc))
        target_ids = [m["id"] for m in found]
        default_context = f"folder {body.folder_id}"
    else:
        raise HTTPException(status_code=422, detail="Provide either message_ids or folder_id")

    messages = await _fetch_bodies(session, target_ids)

    if not messages:
        return SummarizeResponse(groups=[])

    if body.group_by == "sender":
        by_sender: dict[str, list[dict]] = {}
        for m in messages:
            key = m.get("sender") or "unknown"
            by_sender.setdefault(key, []).append(m)
        groups = []
        for sender, msgs in by_sender.items():
            summary = await summarize_messages(msgs, context=f"from {sender}")
            groups.append(SummaryGroup(group=sender, summary=summary))
        return SummarizeResponse(groups=groups)

    summary = await summarize_messages(messages, context=default_context)
    return SummarizeResponse(groups=[SummaryGroup(group=default_context, summary=summary)])
