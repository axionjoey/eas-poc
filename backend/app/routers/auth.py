from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session
from app.schemas import LoginRequest, LoginResponse
from app.ews.client import ews_request
from app.ews.soap_parser import _check_fault, _check_response_class
from app.dependencies import get_session

import xml.etree.ElementTree as ET

router = APIRouter(prefix="/api/auth", tags=["auth"])

_VALIDATE_SOAP = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soap:Envelope'
    ' xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"'
    ' xmlns:t="http://schemas.microsoft.com/exchange/services/2006/types"'
    ' xmlns:m="http://schemas.microsoft.com/exchange/services/2006/messages">'
    '<soap:Header><t:RequestServerVersion Version="Exchange2010_SP2"/></soap:Header>'
    '<soap:Body>'
    "<m:GetFolder>"
    "<m:FolderShape><t:BaseShape>IdOnly</t:BaseShape></m:FolderShape>"
    "<m:FolderIds>"
    '<t:DistinguishedFolderId Id="inbox"/>'
    "</m:FolderIds>"
    "</m:GetFolder>"
    "</soap:Body></soap:Envelope>"
)


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    # Validate credentials via EWS (no device provisioning required)
    try:
        xml = await ews_request(body.server_url, body.username, body.password, _VALIDATE_SOAP)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach Exchange server: {exc}")

    try:
        root = ET.fromstring(xml)
        _check_fault(root)
        _check_response_class(root)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=f"Exchange authentication failed: {exc}")

    session = Session(
        server_url=body.server_url,
        username=body.username,
        password=body.password,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return LoginResponse(session_id=str(session.id))


@router.delete("/logout", status_code=204)
async def logout(
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    await db.delete(session)
    await db.commit()
