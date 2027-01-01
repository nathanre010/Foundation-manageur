"""Ajoute les formations et inscriptions.

Révision : 0006
Révision précédente : 0005
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trainings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("department_code", sa.String(length=12), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("trainer_discord_id", sa.BigInteger(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["department_code"], ["departments.code"], ondelete="RESTRICT"),
    )
    op.create_table(
        "training_enrollments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("training_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("personnel_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("result_note", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'validated', 'failed')",
            name="ck_training_enrollments_status",
        ),
        sa.ForeignKeyConstraint(["training_id"], ["trainings.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["personnel_id"], ["personnel.id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "ix_training_enrollments_personnel_created",
        "training_enrollments",
        ["personnel_id", "created_at"],
    )
    op.create_index(
        "uq_pending_training_enrollment",
        "training_enrollments",
        ["training_id", "personnel_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("uq_pending_training_enrollment", table_name="training_enrollments")
    op.drop_index("ix_training_enrollments_personnel_created", table_name="training_enrollments")
    op.drop_table("training_enrollments")
    op.drop_table("trainings")
