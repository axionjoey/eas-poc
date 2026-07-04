import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Session, MailRule, RuleMoveLog
from app.schemas import RuleCreate, Rule, RuleRunResult, MoveLogEntry
from app.dependencies import get_session
from app.rules_match import FIELDS
from app.rules_engine import apply_rules

router = APIRouter(prefix="/api/rules", tags=["rules"])


def _to_rule(r: MailRule) -> Rule:
    return Rule(
        id=str(r.id),
        field=r.field,
        pattern=r.pattern,
        target_folder_id=r.target_folder_id,
        target_folder_name=r.target_folder_name,
        enabled=r.enabled,
        created_at=r.created_at.isoformat(),
    )


async def _get_own_rule(rule_id: str, session: Session, db: AsyncSession) -> MailRule:
    try:
        rid = uuid.UUID(rule_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Rule not found")
    result = await db.execute(
        select(MailRule).where(
            MailRule.id == rid,
            MailRule.server_url == session.server_url,
            MailRule.username == session.username,
        )
    )
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


@router.get("", response_model=list[Rule])
async def list_rules(session: Session = Depends(get_session), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MailRule)
        .where(MailRule.server_url == session.server_url, MailRule.username == session.username)
        .order_by(MailRule.created_at)
    )
    return [_to_rule(r) for r in result.scalars().all()]


@router.post("", response_model=Rule, status_code=201)
async def create_rule(
    body: RuleCreate,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    if body.field not in FIELDS:
        raise HTTPException(status_code=422, detail=f"field must be one of {FIELDS}")
    if not body.pattern.strip():
        raise HTTPException(status_code=422, detail="pattern must not be empty")

    rule = MailRule(
        server_url=session.server_url,
        username=session.username,
        field=body.field,
        pattern=body.pattern,
        target_folder_id=body.target_folder_id,
        target_folder_name=body.target_folder_name,
        enabled=body.enabled,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return _to_rule(rule)


@router.put("/{rule_id}", response_model=Rule)
async def update_rule(
    rule_id: str,
    body: RuleCreate,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    if body.field not in FIELDS:
        raise HTTPException(status_code=422, detail=f"field must be one of {FIELDS}")
    if not body.pattern.strip():
        raise HTTPException(status_code=422, detail="pattern must not be empty")

    rule = await _get_own_rule(rule_id, session, db)
    rule.field = body.field
    rule.pattern = body.pattern
    rule.target_folder_id = body.target_folder_id
    rule.target_folder_name = body.target_folder_name
    rule.enabled = body.enabled
    await db.commit()
    await db.refresh(rule)
    return _to_rule(rule)


@router.delete("/{rule_id}", status_code=204)
async def delete_rule(
    rule_id: str,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    rule = await _get_own_rule(rule_id, session, db)
    await db.delete(rule)
    await db.commit()


@router.post("/run", response_model=RuleRunResult)
async def run_rules(
    use_ai: Optional[bool] = None,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await apply_rules(session, db, use_ai)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Rule run failed: {exc}")
    return RuleRunResult(**result)


@router.get("/log", response_model=list[MoveLogEntry])
async def get_log(
    limit: int = 50,
    session: Session = Depends(get_session),
    db: AsyncSession = Depends(get_db),
):
    if not (1 <= limit <= 500):
        raise HTTPException(status_code=422, detail="limit must be between 1 and 500")
    result = await db.execute(
        select(RuleMoveLog)
        .where(RuleMoveLog.server_url == session.server_url, RuleMoveLog.username == session.username)
        .order_by(RuleMoveLog.moved_at.desc())
        .limit(limit)
    )
    rows = result.scalars().all()
    return [
        MoveLogEntry(
            subject=r.subject,
            sender=r.sender,
            folder_name=r.folder_name,
            moved_at=r.moved_at.isoformat(),
            by_ai=r.rule_id is None,
        )
        for r in rows
    ]
