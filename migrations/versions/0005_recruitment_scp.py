"""Ajoute les candidatures et les dossiers SCP.

Révision : 0005
Révision précédente : 0004
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recruitments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("discord_id", sa.BigInteger(), nullable=False),
        sa.Column("department_code", sa.String(length=12), nullable=False),
        sa.Column("roleplay_name", sa.String(length=100), nullable=False),
        sa.Column("answers", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reviewer_discord_id", sa.BigInteger(), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'withdrawn')",
            name="ck_recruitments_status",
        ),
        sa.ForeignKeyConstraint(["department_code"], ["departments.code"], ondelete="RESTRICT"),
    )
    op.create_index("ix_recruitments_discord_id", "recruitments", ["discord_id"])
    op.create_index("ix_recruitments_status_created", "recruitments", ["status", "created_at"])
    op.create_index(
        "uq_pending_recruitment_discord_department",
        "recruitments",
        ["discord_id", "department_code"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_table(
        "scp_records",
        sa.Column("scp_id", sa.String(length=30), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("containment_class", sa.String(length=40), nullable=False),
        sa.Column("clearance_level", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("department_code", sa.String(length=12), nullable=True),
        sa.Column("zone", sa.String(length=100), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["department_code"], ["departments.code"], ondelete="SET NULL"),
    )
    op.create_table(
        "scp_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("scp_id", sa.String(length=30), nullable=False),
        sa.Column("author_discord_id", sa.BigInteger(), nullable=False),
        sa.Column("report_type", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["scp_id"], ["scp_records.scp_id"], ondelete="RESTRICT"),
    )
    op.create_index("ix_scp_reports_scp_created", "scp_reports", ["scp_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_scp_reports_scp_created", table_name="scp_reports")
    op.drop_table("scp_reports")
    op.drop_table("scp_records")
    op.drop_index("uq_pending_recruitment_discord_department", table_name="recruitments")
    op.drop_index("ix_recruitments_status_created", table_name="recruitments")
    op.drop_index("ix_recruitments_discord_id", table_name="recruitments")
    op.drop_table("recruitments")
