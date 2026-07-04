"""
Claude API integration: summarize groups of messages and (optionally) classify
unmatched inbox messages into folders.

Model is configurable via ANTHROPIC_MODEL (default claude-haiku-4-5). The
`thinking` parameter is deliberately omitted so any configured model works.
"""
from __future__ import annotations

import json
import logging
import re

from anthropic import AsyncAnthropic
from fastapi import HTTPException

from app.config import settings

log = logging.getLogger("ai")

_MAX_BODY_CHARS = 4000
_client: AsyncAnthropic | None = None


def _get_client() -> AsyncAnthropic:
    global _client
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=503, detail="ANTHROPIC_API_KEY is not configured")
    if _client is None:
        _client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    return _client


def _render_message(m: dict) -> str:
    body = (m.get("body") or "")[:_MAX_BODY_CHARS]
    return (
        f"From: {m.get('sender') or 'unknown'}\n"
        f"Date: {m.get('received') or 'unknown'}\n"
        f"Subject: {m.get('subject') or '(no subject)'}\n"
        f"{body}\n"
    )


async def summarize_messages(messages: list[dict], context: str) -> str:
    """One combined summary of the given messages (dicts from soap_parser)."""
    client = _get_client()
    rendered = "\n---\n".join(_render_message(m) for m in messages)
    response = await client.messages.create(
        model=settings.anthropic_model,
        max_tokens=2000,
        system=(
            "You summarize batches of emails for a busy user. Be concise and factual. "
            "Lead with the most important/actionable items, then group related threads. "
            "Call out deadlines, requests, and money amounts explicitly. Plain text, short bullets."
        ),
        messages=[{
            "role": "user",
            "content": f"Summarize these {len(messages)} emails ({context}):\n\n{rendered}",
        }],
    )
    if response.stop_reason == "refusal":
        raise HTTPException(status_code=502, detail="Model declined to summarize these messages")
    return "".join(b.text for b in response.content if b.type == "text")


async def classify_messages(messages: list[dict], folders: list[dict]) -> dict[str, str]:
    """Ask Claude to pick a folder for each message. Returns {message_id: folder_id}
    with unclassifiable messages omitted."""
    client = _get_client()
    folder_list = "\n".join(f"- {f['name']}" for f in folders)
    by_name = {f["name"].lower(): f["id"] for f in folders}
    numbered = "\n---\n".join(
        f"[{i}]\n{_render_message(m)}" for i, m in enumerate(messages)
    )
    response = await client.messages.create(
        model=settings.anthropic_model,
        max_tokens=1500,
        system=(
            "You file emails into folders. Given folders and emails, output ONLY a JSON object "
            'mapping email index (string) to folder name, e.g. {"0": "Invoices"}. '
            "Omit emails that don't clearly belong in any folder — when unsure, omit. "
            "Never invent folder names."
        ),
        messages=[{
            "role": "user",
            "content": f"Folders:\n{folder_list}\n\nEmails:\n{numbered}",
        }],
    )
    if response.stop_reason == "refusal":
        return {}
    text = "".join(b.text for b in response.content if b.type == "text")
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        log.warning("classify: no JSON in model output: %s", text[:200])
        return {}
    try:
        mapping = json.loads(match.group(0))
    except json.JSONDecodeError:
        log.warning("classify: bad JSON in model output: %s", text[:200])
        return {}
    result: dict[str, str] = {}
    for idx_str, folder_name in mapping.items():
        try:
            idx = int(idx_str)
        except (TypeError, ValueError):
            continue
        folder_id = by_name.get(str(folder_name).strip().lower())
        if folder_id and 0 <= idx < len(messages):
            result[messages[idx]["id"]] = folder_id
    return result
