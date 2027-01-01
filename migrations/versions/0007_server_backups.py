"""Ajoute les instantanés de configuration du serveur.

Révision : 0007
Révision précédente : 0006
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "server_backups",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("guild_id", sa.BigInteger(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "snapshot",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index(
        "ix_server_backups_guild_created",
        "server_backups",
        ["guild_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_server_backups_guild_created", table_name="server_backups")
    op.drop_table("server_backups")
