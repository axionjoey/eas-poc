"""
Background poller: every RULES_POLL_SECONDS, sweep the inbox of each active
(distinct) session and apply that account's mail rules.
"""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Session
from app.rules_engine import apply_rules

log = logging.getLogger("poller")


async def rules_poller() -> None:
    while True:
        await asyncio.sleep(settings.rules_poll_seconds)
        if not settings.rules_poll_enabled:
            continue
        try:
            await _run_once()
        except Exception:
            log.exception("rules_poller: iteration failed")


async def _run_once() -> None:
    async with AsyncSessionLocal() as db:
        from datetime import datetime, timezone

        result = await db.execute(
            select(Session)
            .where(Session.expires_at > datetime.now(timezone.utc))
            .order_by(Session.created_at.desc())
        )
        sessions = result.scalars().all()

        seen: set[tuple[str, str]] = set()
        latest: list[Session] = []
        for s in sessions:
            key = (s.server_url, s.username)
            if key in seen:
                continue
            seen.add(key)
            latest.append(s)

        for s in latest:
            try:
                await apply_rules(s, db)
            except Exception as exc:
                log.warning("rules_poller: apply_rules failed for %s/%s: %s", s.server_url, s.username, exc)
                # shared session: clear any failed transaction so the next account isn't poisoned
                await db.rollback()
                continue
