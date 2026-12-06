import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine
from testcontainers.community.mysql import MySqlContainer


@pytest.fixture(scope="session")
def mysql_container() -> Iterator[MySqlContainer]:
    # Override DATABASE_URL (tasks.ps1 preloads the dev DB) so tests never touch dev data.
    old = os.environ.get("DATABASE_URL")
    with MySqlContainer("mysql:8.4", dialect="pymysql") as mysql:
        url = mysql.get_connection_url()
        assert url.startswith("mysql+pymysql://"), url
        os.environ["DATABASE_URL"] = url.replace("mysql+pymysql://", "mysql+aiomysql://")
        try:
            yield mysql
        finally:
            if old is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = old


@pytest.fixture(scope="session")
def sync_engine(mysql_container: MySqlContainer) -> Iterator[Engine]:
    engine = create_engine(mysql_container.get_connection_url())
    yield engine
    engine.dispose()
