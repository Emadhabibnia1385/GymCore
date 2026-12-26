"""chat — conversations between the coach and the athletes

Revision ID: 0041
Revises: 0040
Create Date: 2026-12-26 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0041"
down_revision: str | None = "0040"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE")),
        sa.Column("title", sa.String(80)),
        sa.Column("members_write", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("closed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_conversations_last_id", "conversations", ["last_id"])
    op.create_index("ix_conversations_person_id", "conversations", ["person_id"], unique=True)
    op.create_table(
        "chat_members",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("person_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("last_read_id", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("from_id", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("conversation_id", "person_id", name="uq_chat_member"),
    )
    op.create_index("ix_chat_members_conversation_id", "chat_members", ["conversation_id"])
    op.create_index("ix_chat_members_person_id", "chat_members", ["person_id"])
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conversation_id", sa.Integer(), sa.ForeignKey("conversations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("persons.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("from_coach", sa.Boolean(), nullable=False),
        sa.Column("text", sa.Text()),
        sa.Column("file", sa.String(80)),
        sa.Column("file_kind", sa.String(10)),
        sa.Column("exercise", sa.String(150)),
        sa.Column("verdict", sa.String(10)),
        sa.Column("removed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_chat_messages_author_id", "chat_messages", ["author_id"])
    op.create_index("ix_chat_messages_conversation_id", "chat_messages", ["conversation_id"])
    op.create_index("ix_chat_messages_verdict", "chat_messages", ["verdict"])


def downgrade() -> None:
    op.drop_table("chat_messages")
    op.drop_table("chat_members")
    op.drop_table("conversations")
