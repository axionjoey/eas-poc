from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session
from app.schemas import LoginRequest, LoginResponse
from app.eas.url_utils import derive_eas_url
from app.eas.client import eas_request, eas_options
from app.eas.xml_builder import folder_sync
from app.eas.xml_parser import parse_folder_sync
from app.dependencies import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    eas_url = derive_eas_url(body.server_url)

    # Validate credentials and discover folder IDs
    try:
        xml_resp = await eas_request(
            eas_url, body.username, body.password,
            "FolderSync", folder_sync("0"),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Cannot reach Exchange server: {exc}")

    parsed = parse_folder_sync(xml_resp)

    if not parsed["contacts_folder_id"] and not parsed["calendar_folder_id"]:
        raise HTTPException(
            status_code=502,
            detail="FolderSync succeeded but no Contacts or Calendar folder was found.",
        )

    session = Session(
        server_url=eas_url,
        username=body.username,
        password=body.password,
        contacts_folder_id=parsed["contacts_folder_id"],
        calendar_folder_id=parsed["calendar_folder_id"],
        contacts_sync_key="0",
        calendar_sync_key="0",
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
