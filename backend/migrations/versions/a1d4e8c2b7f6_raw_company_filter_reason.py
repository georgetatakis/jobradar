"""raw posting company and filter reason, search profile regions and experience cap

Revision ID: a1d4e8c2b7f6
Revises: 3f9c1a7b2d40
Create Date: 2026-12-06 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "a1d4e8c2b7f6"
down_revision: str | Sequence[str] | None = "3f9c1a7b2d40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("raw_postings", sa.Column("company_id", mysql.INTEGER(unsigned=True)))
    op.add_column("raw_postings", sa.Column("filter_reason", mysql.VARCHAR(100)))
    op.create_foreign_key(
        "fk_raw_postings_company_id_companies",
        "raw_postings",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("ix_raw_company_id", "raw_postings", ["company_id"])
    op.add_column("search_profiles", sa.Column("regions", mysql.JSON()))
    op.add_column(
        "search_profiles", sa.Column("max_years_experience", mysql.TINYINT(unsigned=True))
    )


def downgrade() -> None:
    op.drop_column("search_profiles", "max_years_experience")
    op.drop_column("search_profiles", "regions")
    op.drop_constraint("fk_raw_postings_company_id_companies", "raw_postings", type_="foreignkey")
    op.drop_index("ix_raw_company_id", "raw_postings")
    op.drop_column("raw_postings", "filter_reason")
    op.drop_column("raw_postings", "company_id")
