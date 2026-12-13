from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, UniqueConstraint, inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from jobradar.db import models  # noqa: F401  (registers tables on Base.metadata)
from jobradar.db.base import Base

BACKEND_DIR = Path(__file__).resolve().parent.parent
TABLES = {
    "companies",
    "raw_postings",
    "jobs",
    "search_profiles",
    "pipeline_runs",
    "applications",
    "application_events",
}


@pytest.fixture(scope="module")
def alembic_cfg(sync_engine: Engine) -> Config:  # sync_engine ensures the container is up
    return Config(str(BACKEND_DIR / "alembic.ini"))


@pytest.fixture(scope="module")
def migrated(alembic_cfg: Config, sync_engine: Engine) -> Iterator[Engine]:
    command.upgrade(alembic_cfg, "head")
    yield sync_engine


def test_upgrade_creates_tables(migrated: Engine) -> None:
    assert set(inspect(migrated).get_table_names()) == TABLES | {"alembic_version"}


def test_indexes_and_constraints_match_models(migrated: Engine) -> None:
    insp = inspect(migrated)
    for table in Base.metadata.tables.values():
        actual = {i["name"]: i["column_names"] for i in insp.get_indexes(table.name)}
        for idx in table.indexes:
            assert actual[idx.name] == [c.name for c in idx.columns], idx.name
        for uc in (c for c in table.constraints if isinstance(c, UniqueConstraint)):
            assert actual[uc.name] == [c.name for c in uc.columns], uc.name


def test_foreign_keys_restrict(migrated: Engine) -> None:
    insp = inspect(migrated)
    fks = {fk["name"]: fk for t in TABLES for fk in insp.get_foreign_keys(t)}
    restrict = {
        "fk_raw_postings_job_id_jobs",
        "fk_jobs_raw_posting_id_raw_postings",
        "fk_jobs_company_id_companies",
        "fk_raw_postings_company_id_companies",
    }
    new = {
        "fk_applications_job_id_jobs": "SET NULL",
        "fk_application_events_application_id_applications": "CASCADE",
    }
    assert set(fks) == restrict | new.keys()
    assert all(fks[n]["options"].get("ondelete") == "RESTRICT" for n in restrict)
    assert all(fks[n]["options"].get("ondelete") == action for n, action in new.items())


def test_fulltext_index(migrated: Engine) -> None:
    with migrated.connect() as conn:
        rows = conn.execute(text("SHOW INDEX FROM jobs WHERE Key_name = 'ft_jobs_text'")).all()
    assert [r.Column_name for r in rows] == ["title", "description_text"]
    assert {r.Index_type for r in rows} == {"FULLTEXT"}


def test_jobs_check_constraint_name(migrated: Engine) -> None:
    # compare_metadata ignores CHECK constraints, so assert the name and clause directly
    with migrated.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT tc.CONSTRAINT_NAME, cc.CHECK_CLAUSE"
                " FROM information_schema.TABLE_CONSTRAINTS tc"
                " JOIN information_schema.CHECK_CONSTRAINTS cc"
                "   ON cc.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA"
                "  AND cc.CONSTRAINT_NAME = tc.CONSTRAINT_NAME"
                " WHERE tc.CONSTRAINT_TYPE = 'CHECK' AND tc.TABLE_NAME = 'jobs'"
                "   AND tc.TABLE_SCHEMA = DATABASE()"
            )
        ).all()
    assert len(rows) == 1
    assert rows[0].CONSTRAINT_NAME == "ck_jobs_fit_score_range"
    assert "fit_score" in rows[0].CHECK_CLAUSE
    assert "100" in rows[0].CHECK_CLAUSE


def test_no_drift_from_models(migrated: Engine) -> None:
    with migrated.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        assert compare_metadata(ctx, Base.metadata) == []


def _insert_company(conn, name: str = "acme") -> int:  # type: ignore[no-untyped-def]
    return conn.execute(
        text("INSERT INTO companies (name, normalized_name) VALUES (:n, :n)"), {"n": name}
    ).lastrowid


def _insert_raw(conn, source_job_id: str = "1") -> int:  # type: ignore[no-untyped-def]
    return conn.execute(
        text(
            "INSERT INTO raw_postings (source, source_job_id, payload, payload_hash,"
            " fetched_at, last_seen_at) VALUES ('lever', :s, '{}', :h, NOW(6), NOW(6))"
        ),
        {"s": source_job_id, "h": "0" * 64},
    ).lastrowid


def _insert_job(conn, raw_id: int, company_id: int, dedupe_key: str = "a", **extra: object) -> int:  # type: ignore[no-untyped-def]
    cols = {
        "raw_posting_id": raw_id,
        "company_id": company_id,
        "dedupe_key": dedupe_key.ljust(64, "x"),
        "title": "Backend Engineer",
        "description_text": "python sql",
        "url": "https://example.com/j",
        **extra,
    }
    return conn.execute(
        text(f"INSERT INTO jobs ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"),
        cols,
    ).lastrowid


@pytest.fixture
def clean(migrated: Engine) -> Iterator[Engine]:
    yield migrated
    with migrated.begin() as conn:
        conn.execute(text("UPDATE raw_postings SET job_id = NULL"))
        for t in ("jobs", "raw_postings", "companies"):
            conn.execute(text(f"DELETE FROM {t}"))


def test_duplicate_source_job_id_rejected(clean: Engine) -> None:
    with pytest.raises(IntegrityError), clean.begin() as conn:
        _insert_raw(conn, "dup")
        _insert_raw(conn, "dup")


def test_duplicate_dedupe_key_rejected(clean: Engine) -> None:
    with pytest.raises(IntegrityError), clean.begin() as conn:
        c = _insert_company(conn)
        _insert_job(conn, _insert_raw(conn, "1"), c, "same")
        _insert_job(conn, _insert_raw(conn, "2"), c, "same")


def test_fit_score_check(clean: Engine) -> None:
    # MySQL reports CHECK violations (error 3819) as OperationalError, not IntegrityError
    with pytest.raises(DBAPIError, match="ck_jobs_fit_score_range"), clean.begin() as conn:
        _insert_job(conn, _insert_raw(conn), _insert_company(conn), fit_score=101)


def test_company_delete_restricted(clean: Engine) -> None:
    with clean.begin() as conn:
        c = _insert_company(conn)
        _insert_job(conn, _insert_raw(conn), c)
    with pytest.raises(IntegrityError), clean.begin() as conn:
        conn.execute(text("DELETE FROM companies WHERE id = :c"), {"c": c})


def test_updated_at_changes_on_update(clean: Engine) -> None:
    with clean.begin() as conn:
        job = _insert_job(conn, _insert_raw(conn), _insert_company(conn))
        # pin updated_at in the past so the ON UPDATE bump is unambiguous
        conn.execute(
            text("UPDATE jobs SET updated_at = '2000-01-01 00:00:00' WHERE id = :j"), {"j": job}
        )
    with clean.begin() as conn:
        conn.execute(text("UPDATE jobs SET title = 'Changed' WHERE id = :j"), {"j": job})
        updated: datetime = conn.execute(
            text("SELECT updated_at FROM jobs WHERE id = :j"), {"j": job}
        ).scalar_one()
    assert updated.year > 2000


def test_downgrade_then_upgrade(alembic_cfg: Config, migrated: Engine) -> None:
    command.downgrade(alembic_cfg, "base")
    assert set(inspect(migrated).get_table_names()) == {"alembic_version"}
    command.upgrade(alembic_cfg, "head")
    assert set(inspect(migrated).get_table_names()) == TABLES | {"alembic_version"}


def test_downgrade_maps_applied_jobs_to_seen(alembic_cfg: Config, clean: Engine) -> None:
    with clean.begin() as conn:
        job = _insert_job(conn, _insert_raw(conn), _insert_company(conn), status="applied")
    command.downgrade(alembic_cfg, "a1d4e8c2b7f6")
    try:
        with clean.connect() as conn:
            status = conn.execute(text("SELECT status FROM jobs WHERE id = :j"), {"j": job})
            assert status.scalar_one() == "seen"
    finally:
        command.upgrade(alembic_cfg, "head")


def test_downgrade_one_step_drops_new_columns(alembic_cfg: Config, migrated: Engine) -> None:
    def cols(t: str) -> set[str]:
        return {c["name"] for c in inspect(migrated).get_columns(t)}

    assert {"company_id", "filter_reason"} <= cols("raw_postings")
    assert {"regions", "max_years_experience"} <= cols("search_profiles")
    command.downgrade(alembic_cfg, "3f9c1a7b2d40")
    insp = inspect(migrated)
    assert not {"company_id", "filter_reason"} & cols("raw_postings")
    assert not {"regions", "max_years_experience"} & cols("search_profiles")
    assert "ix_raw_company_id" not in {i["name"] for i in insp.get_indexes("raw_postings")}
    assert "fk_raw_postings_company_id_companies" not in {
        fk["name"] for fk in insp.get_foreign_keys("raw_postings")
    }
    command.upgrade(alembic_cfg, "head")
