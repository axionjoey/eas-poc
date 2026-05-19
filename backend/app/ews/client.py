"""
EWS client using NTLM auth (requests + requests-ntlm).
Exchange 2019 only supports NTLM/Negotiate on /EWS, not Basic.
All calls run synchronously in a thread pool so FastAPI stays async.
"""
from __future__ import annotations

import asyncio
import logging
from functools import partial
from urllib.parse import urlparse

import requests
from fastapi import HTTPException
from requests_ntlm import HttpNtlmAuth

from app.config import settings

log = logging.getLogger("ews")

_SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
_T_NS    = "http://schemas.microsoft.com/exchange/services/2006/types"
_M_NS    = "http://schemas.microsoft.com/exchange/services/2006/messages"


def ews_url(server_url: str) -> str:
    parsed = urlparse(server_url)
    return f"{parsed.scheme}://{parsed.netloc}/EWS/Exchange.asmx"


def _do_request(url: str, username: str, password: str, body: str, verify: bool) -> str:
    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "Accept": "text/xml",
    }
    auth = HttpNtlmAuth(username, password)
    resp = requests.post(url, auth=auth, headers=headers,
                         data=body.encode("utf-8"), verify=verify, timeout=30)
    if resp.status_code == 401:
        raise HTTPException(status_code=401, detail="Exchange authentication failed (EWS)")
    if not resp.ok:
        raise HTTPException(status_code=502,
                            detail=f"EWS returned HTTP {resp.status_code}: {resp.text[:200]}")
    log.debug("EWS response:\n%s", resp.text)
    return resp.text


async def ews_request(server_url: str, username: str, password: str, body: str) -> str:
    url = ews_url(server_url)
    fn = partial(_do_request, url, username, password, body, settings.verify_ssl)
    return await asyncio.to_thread(fn)
