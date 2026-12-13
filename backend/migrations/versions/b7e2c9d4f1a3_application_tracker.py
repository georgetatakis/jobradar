"""application tracker: applications, application_events, jobs.status 'applied'

Revision ID: b7e2c9d4f1a3
Revises: a1d4e8c2b7f6
Create Date: 2026-12-12 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "b7e2c9d4f1a3"
down_revision: str | Sequence[str] | None = "a1d4e8c2b7f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("CURRENT_TIMESTAMP(6)")
_NOW_ON_UPDATE = sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")
_STATUSES = (
    "applied",
    "screening",
    "interviewing",
    "offer",
    "rejected",
    "withdrawn",
    "ghosted",
)
_OPTS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


def _job_status(*values: str) -> sa.Enum:
    return sa.Enum(*values, name="job_status")


def upgrade() -> None:
    op.alter_column(
        "jobs",
        "status",
        existing_type=_job_status("new", "seen", "hidden", "saved"),
        type_=_job_status("new", "seen", "hidden", "saved", "applied"),
        existing_nullable=False,
        existing_server_default="new",
    )
    op.create_table(
        "applications",
        sa.Column("id", mysql.INTEGER(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("job_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.Column("company", mysql.VARCHAR(200), nullable=False),
        sa.Column("title", mysql.VARCHAR(300), nullable=False),
        sa.Column("url", mysql.VARCHAR(2048), nullable=True),
        sa.Column("location", mysql.VARCHAR(300), nullable=True),
        sa.Column(
            "status",
            sa.Enum(*_STATUSES, name="application_status"),
            server_default="applied",
            nullable=False,
        ),
        sa.Column("applied_on", sa.Date(), nullable=False),
        sa.Column("salary_asked", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("salary_currency", mysql.CHAR(3), nullable=True),
        sa.Column("cover_letter", sa.Text(), nullable=True),
        sa.Column("contact_name", mysql.VARCHAR(200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("next_step", mysql.VARCHAR(300), nullable=True),
        sa.Column("next_step_date", sa.Date(), nullable=True),
        sa.Column("created_at", mysql.DATETIME(fsp=6), server_default=_NOW, nullable=False),
        sa.Column(
            "updated_at", mysql.DATETIME(fsp=6), server_default=_NOW_ON_UPDATE, nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["job_id"], ["jobs.id"], name="fk_applications_job_id_jobs", ondelete="SET NULL"
        ),
        sa.UniqueConstraint("job_id", name="uq_applications_job"),
        **_OPTS,
    )
    op.create_index("ix_applications_status_applied", "applications", ["status", "applied_on"])
    op.create_index("ix_applications_next_step_date", "applications", ["next_step_date"])
    op.create_table(
        "application_events",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("application_id", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("from_status", sa.Enum(*_STATUSES, name="application_status"), nullable=True),
        sa.Column("to_status", sa.Enum(*_STATUSES, name="application_status"), nullable=False),
        sa.Column("occurred_at", mysql.DATETIME(fsp=6), server_default=_NOW, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name="fk_application_events_application_id_applications",
            ondelete="CASCADE",
        ),
        **_OPTS,
    )
    op.create_index(
        "ix_application_events_app_time", "application_events", ["application_id", "occurred_at"]
    )


def downgrade() -> None:
    op.drop_table("application_events")
    op.drop_table("applications")
    op.execute("UPDATE jobs SET status = 'seen' WHERE status = 'applied'")
    op.alter_column(
        "jobs",
        "status",
        existing_type=_job_status("new", "seen", "hidden", "saved", "applied"),
        type_=_job_status("new", "seen", "hidden", "saved"),
        existing_nullable=False,
        existing_server_default="new",
    )
