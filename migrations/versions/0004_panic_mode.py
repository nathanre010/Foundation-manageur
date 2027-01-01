"""Ajoute les sessions du Panic Mode.

Révision : 0004
Révision précédente : 0003
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "panic_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False),
        sa.Column("started_by", sa.BigInteger(), nullable=False),
        sa.Column("ended_by", sa.BigInteger(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_panic_sessions_guild_started",
        "panic_sessions",
        ["guild_id", "started_at"],
    )
    op.create_index(
        "uq_panic_sessions_one_active_per_guild",
        "panic_sessions",
        ["guild_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
        sqlite_where=sa.text("ended_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_panic_sessions_one_active_per_guild", table_name="panic_sessions")
    op.drop_index("ix_panic_sessions_guild_started", table_name="panic_sessions")
    op.drop_table("panic_sessions")
