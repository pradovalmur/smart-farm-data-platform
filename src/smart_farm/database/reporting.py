"""Read-only transactional sessions for analytical reporting."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.orm import Session

from smart_farm.database.session import get_session_factory


@contextmanager
def reporting_session() -> Iterator[Session]:
    """Provide a consistent read-only PostgreSQL snapshot."""
    with get_session_factory()() as session, session.begin():
        session.execute(
            text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        )

        yield session
