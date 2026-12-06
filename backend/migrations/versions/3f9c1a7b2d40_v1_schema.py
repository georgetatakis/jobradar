"""v1 schema

Revision ID: 3f9c1a7b2d40
Revises:
Create Date: 2026-12-05 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "3f9c1a7b2d40"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NOW = sa.text("CURRENT_TIMESTAMP(6)")
_NOW_ON_UPDATE = sa.text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")
_OPTS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

_SOURCES = ("greenhouse", "lever", "ashby", "adzuna", "usajobs", "remotive", "jsearch")


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", mysql.INTEGER(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("name", mysql.VARCHAR(200), nullable=False),
        sa.Column("normalized_name", mysql.VARCHAR(200), nullable=False),
        sa.Column(
            "ats_type", sa.Enum("greenhouse", "lever", "ashby", name="ats_type"), nullable=True
        ),
        sa.Column("ats_slug", mysql.VARCHAR(100), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), server_default=_NOW, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_name", name="uq_companies_normalized_name"),
        sa.UniqueConstraint("ats_type", "ats_slug", name="uq_companies_ats"),
        **_OPTS,
    )
    op.create_index("ix_companies_ats_active", "companies", ["ats_type", "active"])

    # job_id FK is added after jobs exists (circular reference)
    op.create_table(
        "raw_postings",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("source", sa.Enum(*_SOURCES, name="source"), nullable=False),
        sa.Column("source_job_id", mysql.VARCHAR(255), nullable=False),
        sa.Column("payload", mysql.JSON(), nullable=False),
        sa.Column("payload_hash", mysql.CHAR(64), nullable=False),
        sa.Column("fetched_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("last_seen_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("processed_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column(
            "outcome",
            sa.Enum("job", "duplicate", "filtered", "error", name="outcome"),
            nullable=True,
        ),
        sa.Column("job_id", mysql.BIGINT(unsigned=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "source_job_id", name="uq_raw_source_job"),
        **_OPTS,
    )
    op.create_index("ix_raw_processed_at", "raw_postings", ["processed_at"])
    op.create_index("ix_raw_outcome", "raw_postings", ["outcome"])
    op.create_index("ix_raw_job_id", "raw_postings", ["job_id"])

    op.create_table(
        "jobs",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("raw_posting_id", mysql.BIGINT(unsigned=True), nullable=False),
        sa.Column("company_id", mysql.INTEGER(unsigned=True), nullable=False),
        sa.Column("dedupe_key", mysql.CHAR(64), nullable=False),
        sa.Column("title", mysql.VARCHAR(300), nullable=False),
        sa.Column("location", mysql.VARCHAR(300), nullable=True),
        sa.Column(
            "workplace_type",
            sa.Enum("remote", "hybrid", "onsite", "unknown", name="workplace_type"),
            server_default="unknown",
            nullable=False,
        ),
        sa.Column(
            "seniority",
            sa.Enum("intern", "entry", "mid", "senior", "unknown", name="seniority"),
            server_default="unknown",
            nullable=False,
        ),
        sa.Column("salary_min", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("salary_max", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("salary_currency", mysql.CHAR(3), nullable=True),
        sa.Column("description_text", mysql.MEDIUMTEXT(), nullable=False),
        sa.Column("url", mysql.VARCHAR(2048), nullable=False),
        sa.Column("posted_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column("fit_score", mysql.TINYINT(unsigned=True), nullable=True),
        sa.Column("fit_reason", sa.Text(), nullable=True),
        sa.Column("tags", mysql.JSON(), nullable=True),
        sa.Column(
            "classification_status",
            sa.Enum("pending", "classified", "unclassified", name="classification_status"),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("prompt_version", mysql.VARCHAR(32), nullable=True),
        sa.Column("classified_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column(
            "status",
            sa.Enum("new", "seen", "hidden", "saved", name="job_status"),
            server_default="new",
            nullable=False,
        ),
        sa.Column("created_at", mysql.DATETIME(fsp=6), server_default=_NOW, nullable=False),
        sa.Column(
            "updated_at", mysql.DATETIME(fsp=6), server_default=_NOW_ON_UPDATE, nullable=False
        ),
        sa.CheckConstraint("fit_score <= 100", name="ck_jobs_fit_score_range"),
        sa.ForeignKeyConstraint(
            ["raw_posting_id"],
            ["raw_postings.id"],
            name="fk_jobs_raw_posting_id_raw_postings",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name="fk_jobs_company_id_companies",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("raw_posting_id", name="uq_jobs_raw_posting"),
        sa.UniqueConstraint("dedupe_key", name="uq_jobs_dedupe_key"),
        **_OPTS,
    )
    op.create_index("ix_jobs_company", "jobs", ["company_id"])
    op.create_index("ix_jobs_classification_status", "jobs", ["classification_status"])
    op.create_index("ix_jobs_status_fit", "jobs", ["status", "fit_score"])
    op.create_index("ix_jobs_status_posted", "jobs", ["status", "posted_at"])
    op.create_index("ix_jobs_salary_min", "jobs", ["salary_min"])
    op.create_index("ix_jobs_seniority", "jobs", ["seniority"])
    op.create_index("ix_jobs_workplace", "jobs", ["workplace_type"])
    op.create_index("ft_jobs_text", "jobs", ["title", "description_text"], mysql_prefix="FULLTEXT")

    op.create_table(
        "search_profiles",
        sa.Column("id", mysql.INTEGER(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("name", mysql.VARCHAR(100), nullable=False),
        sa.Column("keywords", mysql.JSON(), nullable=False),
        sa.Column("exclude_keywords", mysql.JSON(), nullable=False),
        sa.Column("seniority", mysql.JSON(), nullable=False),
        sa.Column("workplace", mysql.JSON(), nullable=False),
        sa.Column("min_salary", mysql.INTEGER(unsigned=True), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", mysql.DATETIME(fsp=6), server_default=_NOW, nullable=False),
        sa.Column(
            "updated_at", mysql.DATETIME(fsp=6), server_default=_NOW_ON_UPDATE, nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_search_profiles_name"),
        **_OPTS,
    )
    op.create_index("ix_search_profiles_active", "search_profiles", ["active"])

    op.create_table(
        "pipeline_runs",
        sa.Column("id", mysql.BIGINT(unsigned=True), autoincrement=True, nullable=False),
        sa.Column("source", sa.Enum(*_SOURCES, name="source"), nullable=False),
        sa.Column("started_at", mysql.DATETIME(fsp=6), nullable=False),
        sa.Column("finished_at", mysql.DATETIME(fsp=6), nullable=True),
        sa.Column(
            "status",
            sa.Enum("running", "success", "partial", "failed", name="run_status"),
            server_default="running",
            nullable=False,
        ),
        sa.Column(
            "fetched", mysql.INTEGER(unsigned=True), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "inserted", mysql.INTEGER(unsigned=True), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "filtered", mysql.INTEGER(unsigned=True), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "classified", mysql.INTEGER(unsigned=True), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "errors", mysql.INTEGER(unsigned=True), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        **_OPTS,
    )
    op.create_index("ix_runs_started", "pipeline_runs", ["started_at"])
    op.create_index("ix_runs_source_started", "pipeline_runs", ["source", "started_at"])

    op.create_foreign_key(
        "fk_raw_postings_job_id_jobs",
        "raw_postings",
        "jobs",
        ["job_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_raw_postings_job_id_jobs", "raw_postings", type_="foreignkey")
    op.drop_table("pipeline_runs")
    op.drop_table("search_profiles")
    op.drop_table("jobs")
    op.drop_table("raw_postings")
    op.drop_table("companies")
