import base64
from typing import Any

import httpx
from fastapi import HTTPException

from app.config import settings


DEVICE_ID = "EASPOC001"
DEVICE_TYPE = "WindowsMail"
EAS_VERSION = "14.1"


def _basic_auth(username: str, password: str) -> str:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return f"Basic {token}"


async def eas_request(
    server_url: str,
    username: str,
    password: str,
    cmd: str,
    xml_body: str,
) -> str:
    """
    POST an EAS command and return the response body as a string.
    Raises HTTPException on non-2xx or unexpected WBXML response.
    """
    params = {
        "Cmd": cmd,
        "User": username,
        "DeviceId": DEVICE_ID,
        "DeviceType": DEVICE_TYPE,
    }
    headers = {
        "Authorization": _basic_auth(username, password),
        "MS-ASProtocolVersion": EAS_VERSION,
        "Content-Type": "text/xml",
        "Accept": "text/xml, application/vnd.ms-sync.wbxml",
    }

    async with httpx.AsyncClient(verify=settings.verify_ssl, timeout=30.0) as client:
        response = await client.post(
            server_url,
            params=params,
            headers=headers,
            content=xml_body.encode("utf-8"),
        )

    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="Exchange authentication failed")
    if response.status_code not in (200, 207):
        raise HTTPException(
            status_code=502,
            detail=f"Exchange server returned {response.status_code}",
        )

    ct = response.headers.get("content-type", "")
    if "wbxml" in ct and "text/xml" not in ct:
        raise HTTPException(
            status_code=501,
            detail=(
                "Exchange server responded with WBXML binary encoding. "
                "This PoC uses plain XML only. "
                "To fix: implement WBXML decoding in eas/client.py using a library such as 'wbxmllib'."
            ),
        )

    return response.text


async def eas_options(server_url: str, username: str, password: str) -> dict[str, Any]:
    """Send OPTIONS to validate credentials and discover supported protocol versions."""
    headers = {"Authorization": _basic_auth(username, password)}
    async with httpx.AsyncClient(verify=settings.verify_ssl, timeout=15.0) as client:
        response = await client.options(server_url, headers=headers)
    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="Exchange authentication failed")
    return dict(response.headers)
