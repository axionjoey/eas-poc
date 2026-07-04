"""add mail_rules and rule_move_log

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mail_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("server_url", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("field", sa.String(), nullable=False),
        sa.Column("pattern", sa.String(), nullable=False),
        sa.Column("target_folder_id", sa.String(), nullable=False),
        sa.Column("target_folder_name", sa.String(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_mail_rules_owner", "mail_rules", ["server_url", "username"])

    op.create_table(
        "rule_move_log",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("rule_id", UUID(as_uuid=True), nullable=True),
        sa.Column("server_url", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("subject", sa.String(), nullable=True),
        sa.Column("sender", sa.String(), nullable=True),
        sa.Column("folder_name", sa.String(), nullable=False),
        sa.Column("moved_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rule_move_log_owner", "rule_move_log", ["server_url", "username"])


def downgrade() -> None:
    op.drop_index("ix_rule_move_log_owner", table_name="rule_move_log")
    op.drop_table("rule_move_log")
    op.drop_index("ix_mail_rules_owner", table_name="mail_rules")
    op.drop_table("mail_rules")
