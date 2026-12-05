from pathlib import Path

import duckdb
import pytest

SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")


@pytest.fixture
def con():
    """Свежая in-memory база DuckDB со схемой и данными из schema.sql."""
    connection = duckdb.connect()
    connection.execute(SCHEMA)
    yield connection
    connection.close()


def rows(con, sql: str) -> list[tuple]:
    return con.execute(sql).fetchall()
