"""
Apply mail rules for one account: sweep the inbox, move matches, log moves.
Used by the manual "Run rules" endpoint and the background poller.
"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Session, MailRule, RuleMoveLog
from app.rules_match import first_matching_rule
from app.ews.client import ews_request
from app.ews import soap_builder as sb
from app.ews import soap_parser as sp

log = logging.getLogger("rules")

# Default folders that are never AI-classification targets
_EXCLUDED_FOLDERS = {"inbox", "sent items", "deleted items", "drafts", "junk email", "outbox", "conversation history"}


async def _ews(session: Session, body: str) -> str:
    return await ews_request(session.server_url, session.username, session.password, body)


async def apply_rules(session: Session, db: AsyncSession, use_ai: bool | None = None) -> dict:
    """Sweep the inbox for this session's account. Returns counts + move details."""
    if use_ai is None:
        use_ai = settings.ai_classify

    rules = (
        (await db.execute(
            select(MailRule).where(
                MailRule.server_url == session.server_url,
                MailRule.username == session.username,
                MailRule.enabled.is_(True),
            ).order_by(MailRule.created_at)
        )).scalars().all()
    )

    inbox = sp.parse_find_messages(await _ews(session, sb.find_messages("inbox")))

    # Field rules first
    moves: dict[str, dict] = {}  # message_id -> {folder_id, folder_name, rule_id}
    for msg in inbox:
        rule = first_matching_rule(rules, msg.get("sender"), msg.get("subject"))
        if rule:
            moves[msg["id"]] = {
                "folder_id": rule.target_folder_id,
                "folder_name": rule.target_folder_name,
                "rule_id": rule.id,
                "msg": msg,
            }

    ai_count = 0
    if use_ai and settings.anthropic_api_key:
        unmatched = [m for m in inbox if m["id"] not in moves]
        if unmatched:
            folders = sp.parse_find_folders(await _ews(session, sb.find_mail_folders()))
            candidates = [f for f in folders if f["name"].lower() not in _EXCLUDED_FOLDERS]
            if candidates:
                from app.ai import classify_messages
                folder_by_id = {f["id"]: f for f in candidates}
                try:
                    mapping = await classify_messages(unmatched, candidates)
                except Exception as exc:
                    log.warning("AI classification failed: %s", exc)
                    mapping = {}
                msg_by_id = {m["id"]: m for m in unmatched}
                for msg_id, folder_id in mapping.items():
                    moves[msg_id] = {
                        "folder_id": folder_id,
                        "folder_name": folder_by_id[folder_id]["name"],
                        "rule_id": None,
                        "msg": msg_by_id[msg_id],
                    }
                    ai_count += 1

    # Execute moves, batched per target folder
    by_folder: dict[str, list[str]] = {}
    for msg_id, mv in moves.items():
        by_folder.setdefault(mv["folder_id"], []).append(msg_id)

    moved = []
    for folder_id, ids in by_folder.items():
        try:
            sp.parse_move_items(await _ews(session, sb.move_items(ids, folder_id)))
        except Exception as exc:
            log.warning("MoveItem failed for folder %s: %s", folder_id, exc)
            continue
        for msg_id in ids:
            mv = moves[msg_id]
            db.add(RuleMoveLog(
                rule_id=mv["rule_id"],
                server_url=session.server_url,
                username=session.username,
                subject=mv["msg"].get("subject"),
                sender=mv["msg"].get("sender"),
                folder_name=mv["folder_name"],
            ))
            moved.append({
                "subject": mv["msg"].get("subject"),
                "sender": mv["msg"].get("sender"),
                "folder_name": mv["folder_name"],
                "by_ai": mv["rule_id"] is None,
            })
    await db.commit()
    return {"scanned": len(inbox), "moved": moved, "ai_moved": ai_count}
