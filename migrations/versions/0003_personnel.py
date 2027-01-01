"""Ajoute les fiches du personnel et leur historique.

Révision : 0003
Révision précédente : 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "personnel",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True),
        sa.Column("discord_id", sa.BigInteger(), nullable=False),
        sa.Column("roleplay_name", sa.String(length=100), nullable=False),
        sa.Column("department_code", sa.String(length=12), nullable=True),
        sa.Column("rank", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["department_code"], ["departments.code"], ondelete="SET NULL"),
    )
    op.create_index("ix_personnel_discord_id", "personnel", ["discord_id"], unique=True)
    op.create_table(
        "personnel_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("personnel_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column("actor_discord_id", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["personnel_id"], ["personnel.id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_personnel_history_personnel_id", "personnel_history", ["personnel_id"])


def downgrade() -> None:
    op.drop_index("ix_personnel_history_personnel_id", table_name="personnel_history")
    op.drop_table("personnel_history")
    op.drop_index("ix_personnel_discord_id", table_name="personnel")
    op.drop_table("personnel")
