"""Tests for transactional reporting sessions."""

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.orm import Session

from smart_farm.database.reporting import reporting_session


@pytest.fixture
def session() -> MagicMock:
    mock = MagicMock(spec=Session)
    mock.__enter__.return_value = mock
    return mock


def test_reporting_session(session: MagicMock) -> None:
    with patch("smart_farm.database.reporting.get_session_factory") as factory:
        factory.return_value.return_value = session

        with reporting_session() as active_session:
            assert active_session is session

        session.begin.assert_called_once()
        session.execute.assert_called_once()

        statement = session.execute.call_args.args[0]

        assert str(statement) == (
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
        )

        session.begin.return_value.__exit__.assert_called_once_with(None, None, None)

        session.__exit__.assert_called_once_with(None, None, None)


def test_reporting_session_exception(
    session: MagicMock,
) -> None:
    with patch("smart_farm.database.reporting.get_session_factory") as factory:
        factory.return_value.return_value = session

        with (
            pytest.raises(RuntimeError, match="Reporting failed"),
            reporting_session(),
        ):
            raise RuntimeError("Reporting failed")

        session.begin.return_value.__exit__.assert_called_once()
        session.__exit__.assert_called_once()

        error_type = session.begin.return_value.__exit__.call_args.args[0]

        assert error_type is RuntimeError
