import enum
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CHAR,
    VARCHAR,
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import (
    BIGINT,
    DATETIME,
    INTEGER,
    JSON,
    MEDIUMTEXT,
    TINYINT,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from jobradar.db.base import Base

# shortcut: server-side timestamps assume the MySQL server runs in UTC (the official image
# does); set time_zone explicitly if that changes

_NOW = text("CURRENT_TIMESTAMP(6)")
_NOW_ON_UPDATE = text("CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6)")
_TABLE_OPTS = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
}


class Source(enum.StrEnum):
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    ADZUNA = "adzuna"
    USAJOBS = "usajobs"
    REMOTIVE = "remotive"
    JSEARCH = "jsearch"


class AtsType(enum.StrEnum):
    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"


class Outcome(enum.StrEnum):
    JOB = "job"
    DUPLICATE = "duplicate"
    FILTERED = "filtered"
    ERROR = "error"


class WorkplaceType(enum.StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class Seniority(enum.StrEnum):
    INTERN = "intern"
    ENTRY = "entry"
    MID = "mid"
    SENIOR = "senior"
    UNKNOWN = "unknown"


class ClassificationStatus(enum.StrEnum):
    PENDING = "pending"
    CLASSIFIED = "classified"
    UNCLASSIFIED = "unclassified"


class JobStatus(enum.StrEnum):
    NEW = "new"
    SEEN = "seen"
    HIDDEN = "hidden"
    SAVED = "saved"
    APPLIED = "applied"


class ApplicationStatus(enum.StrEnum):
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEWING = "interviewing"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    GHOSTED = "ghosted"


class RunStatus(enum.StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


def _enum(cls: type[enum.StrEnum], name: str) -> Enum:
    return Enum(cls, name=name, values_callable=lambda e: [m.value for m in e], native_enum=True)


def _ts() -> DATETIME:
    return DATETIME(fsp=6)


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("normalized_name", name="uq_companies_normalized_name"),
        UniqueConstraint("ats_type", "ats_slug", name="uq_companies_ats"),
        Index("ix_companies_ats_active", "ats_type", "active"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(VARCHAR(200))
    normalized_name: Mapped[str] = mapped_column(VARCHAR(200))
    ats_type: Mapped[AtsType | None] = mapped_column(_enum(AtsType, "ats_type"), nullable=True)
    ats_slug: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW)


class RawPosting(Base):
    __tablename__ = "raw_postings"
    __table_args__ = (
        UniqueConstraint("source", "source_job_id", name="uq_raw_source_job"),
        Index("ix_raw_processed_at", "processed_at"),
        Index("ix_raw_outcome", "outcome"),
        Index("ix_raw_job_id", "job_id"),
        Index("ix_raw_company_id", "company_id"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    source: Mapped[Source] = mapped_column(_enum(Source, "source"))
    source_job_id: Mapped[str] = mapped_column(VARCHAR(255))
    payload: Mapped[Any] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(CHAR(64))
    fetched_at: Mapped[datetime] = mapped_column(_ts())
    last_seen_at: Mapped[datetime] = mapped_column(_ts())
    processed_at: Mapped[datetime | None] = mapped_column(_ts(), nullable=True)
    outcome: Mapped[Outcome | None] = mapped_column(_enum(Outcome, "outcome"), nullable=True)
    # set for both 'job' and 'duplicate'; use_alter because jobs.raw_posting_id points back here
    job_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "jobs.id", use_alter=True, name="fk_raw_postings_job_id_jobs", ondelete="RESTRICT"
        ),
        nullable=True,
    )
    company_id: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey(
            "companies.id", name="fk_raw_postings_company_id_companies", ondelete="RESTRICT"
        ),
        nullable=True,
    )
    filter_reason: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("raw_posting_id", name="uq_jobs_raw_posting"),
        UniqueConstraint("dedupe_key", name="uq_jobs_dedupe_key"),
        CheckConstraint("fit_score <= 100", name="ck_jobs_fit_score_range"),
        Index("ix_jobs_company", "company_id"),
        Index("ix_jobs_classification_status", "classification_status"),
        Index("ix_jobs_status_fit", "status", "fit_score"),
        Index("ix_jobs_status_posted", "status", "posted_at"),
        Index("ix_jobs_salary_min", "salary_min"),
        Index("ix_jobs_seniority", "seniority"),
        Index("ix_jobs_workplace", "workplace_type"),
        Index("ft_jobs_text", "title", "description_text", mysql_prefix="FULLTEXT"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    raw_posting_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "raw_postings.id", name="fk_jobs_raw_posting_id_raw_postings", ondelete="RESTRICT"
        ),
    )
    company_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey("companies.id", name="fk_jobs_company_id_companies", ondelete="RESTRICT"),
    )
    dedupe_key: Mapped[str] = mapped_column(CHAR(64))
    title: Mapped[str] = mapped_column(VARCHAR(300))
    location: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
    workplace_type: Mapped[WorkplaceType] = mapped_column(
        _enum(WorkplaceType, "workplace_type"), server_default=WorkplaceType.UNKNOWN.value
    )
    seniority: Mapped[Seniority] = mapped_column(
        _enum(Seniority, "seniority"), server_default=Seniority.UNKNOWN.value
    )
    # annual
    salary_min: Mapped[int | None] = mapped_column(INTEGER(unsigned=True), nullable=True)
    salary_max: Mapped[int | None] = mapped_column(INTEGER(unsigned=True), nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    description_text: Mapped[str] = mapped_column(MEDIUMTEXT)
    url: Mapped[str] = mapped_column(VARCHAR(2048))
    posted_at: Mapped[datetime | None] = mapped_column(_ts(), nullable=True)
    fit_score: Mapped[int | None] = mapped_column(TINYINT(unsigned=True), nullable=True)
    fit_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    classification_status: Mapped[ClassificationStatus] = mapped_column(
        _enum(ClassificationStatus, "classification_status"),
        server_default=ClassificationStatus.PENDING.value,
    )
    prompt_version: Mapped[str | None] = mapped_column(VARCHAR(32), nullable=True)
    classified_at: Mapped[datetime | None] = mapped_column(_ts(), nullable=True)
    status: Mapped[JobStatus] = mapped_column(
        _enum(JobStatus, "job_status"), server_default=JobStatus.NEW.value
    )
    created_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW)
    updated_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW_ON_UPDATE)


class SearchProfile(Base):
    __tablename__ = "search_profiles"
    __table_args__ = (
        UniqueConstraint("name", name="uq_search_profiles_name"),
        Index("ix_search_profiles_active", "active"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(VARCHAR(100))
    keywords: Mapped[Any] = mapped_column(JSON)
    exclude_keywords: Mapped[Any] = mapped_column(JSON)
    seniority: Mapped[Any] = mapped_column(JSON)
    workplace: Mapped[Any] = mapped_column(JSON)
    min_salary: Mapped[int | None] = mapped_column(INTEGER(unsigned=True), nullable=True)
    regions: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    max_years_experience: Mapped[int | None] = mapped_column(TINYINT(unsigned=True), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW)
    updated_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW_ON_UPDATE)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = (
        Index("ix_runs_started", "started_at"),
        Index("ix_runs_source_started", "source", "started_at"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    source: Mapped[Source] = mapped_column(_enum(Source, "source"))
    started_at: Mapped[datetime] = mapped_column(_ts())
    finished_at: Mapped[datetime | None] = mapped_column(_ts(), nullable=True)
    status: Mapped[RunStatus] = mapped_column(
        _enum(RunStatus, "run_status"), server_default=RunStatus.RUNNING.value
    )
    fetched: Mapped[int] = mapped_column(INTEGER(unsigned=True), server_default=text("0"))
    inserted: Mapped[int] = mapped_column(INTEGER(unsigned=True), server_default=text("0"))
    filtered: Mapped[int] = mapped_column(INTEGER(unsigned=True), server_default=text("0"))
    classified: Mapped[int] = mapped_column(INTEGER(unsigned=True), server_default=text("0"))
    errors: Mapped[int] = mapped_column(INTEGER(unsigned=True), server_default=text("0"))
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_applications_job"),
        Index("ix_applications_status_applied", "status", "applied_on"),
        Index("ix_applications_next_step_date", "next_step_date"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    job_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey("jobs.id", name="fk_applications_job_id_jobs", ondelete="SET NULL"),
        nullable=True,
    )
    company: Mapped[str] = mapped_column(VARCHAR(200))
    title: Mapped[str] = mapped_column(VARCHAR(300))
    url: Mapped[str | None] = mapped_column(VARCHAR(2048), nullable=True)
    location: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
    status: Mapped[ApplicationStatus] = mapped_column(
        _enum(ApplicationStatus, "application_status"),
        server_default=ApplicationStatus.APPLIED.value,
    )
    applied_on: Mapped[date] = mapped_column(Date)
    salary_asked: Mapped[int | None] = mapped_column(INTEGER(unsigned=True), nullable=True)
    salary_currency: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    cover_letter: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_name: Mapped[str | None] = mapped_column(VARCHAR(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_step: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
    next_step_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW)
    updated_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW_ON_UPDATE)

    events: Mapped[list["ApplicationEvent"]] = relationship(
        order_by="ApplicationEvent.occurred_at, ApplicationEvent.id",
        passive_deletes=True,
    )


class ApplicationEvent(Base):
    __tablename__ = "application_events"
    __table_args__ = (
        Index("ix_application_events_app_time", "application_id", "occurred_at"),
        _TABLE_OPTS,
    )

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True),
        ForeignKey(
            "applications.id",
            name="fk_application_events_application_id_applications",
            ondelete="CASCADE",
        ),
    )
    from_status: Mapped[ApplicationStatus | None] = mapped_column(
        _enum(ApplicationStatus, "application_status"), nullable=True
    )
    to_status: Mapped[ApplicationStatus] = mapped_column(
        _enum(ApplicationStatus, "application_status")
    )
    occurred_at: Mapped[datetime] = mapped_column(_ts(), server_default=_NOW)
