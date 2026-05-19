import base64
import logging
from typing import Any

import httpx
from fastapi import HTTPException

from app.config import settings
from app.eas import wbxml as wbxml_decoder

log = logging.getLogger("eas")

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
    policy_key: str | None = None,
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
    try:
        request_body = wbxml_decoder.encode(xml_body)
        content_type = "application/vnd.ms-sync.wbxml"
    except Exception as enc_err:
        log.warning("WBXML encode failed (%s), falling back to plain XML", enc_err)
        request_body = xml_body.encode("utf-8")
        content_type = "text/xml"

    headers = {
        "Authorization": _basic_auth(username, password),
        "MS-ASProtocolVersion": EAS_VERSION,
        "Content-Type": content_type,
        "Accept": "application/vnd.ms-sync.wbxml",
        "X-MS-PolicyKey": policy_key if policy_key is not None else "0",
    }

    async with httpx.AsyncClient(verify=settings.verify_ssl, timeout=30.0) as client:
        response = await client.post(
            server_url,
            params=params,
            headers=headers,
            content=request_body,
        )

    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="Exchange authentication failed")
    if response.status_code not in (200, 207):
        raise HTTPException(
            status_code=502,
            detail=f"Exchange server returned {response.status_code}",
        )

    ct = response.headers.get("content-type", "")
    if "wbxml" in ct:
        raw = response.content
        hex_dump = raw.hex(" ")
        log.warning("EAS %s raw WBXML bytes (%d): %s", cmd, len(raw), hex_dump)
        try:
            xml = wbxml_decoder.decode(raw)
            log.warning("EAS %s decoded WBXML → XML:\n%s", cmd, xml)
            return xml
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Failed to decode WBXML response from Exchange server: {exc}",
            )

    log.warning("EAS %s plain XML response:\n%s", cmd, response.text)
    return response.text


async def eas_options(server_url: str, username: str, password: str) -> dict[str, Any]:
    """Send OPTIONS to validate credentials and discover supported protocol versions."""
    headers = {"Authorization": _basic_auth(username, password)}
    async with httpx.AsyncClient(verify=settings.verify_ssl, timeout=15.0) as client:
        response = await client.options(server_url, headers=headers)
    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="Exchange authentication failed")
    return dict(response.headers)
