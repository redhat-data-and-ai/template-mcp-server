"""Tests for MCPConnectionErrorFilter and ENABLE_MCP_CONNECTION_FILTER."""

import logging

import pytest

from template_mcp_server.src.settings import Settings
from template_mcp_server.utils.pylogger import (
    MCP_CONNECTION_FILTER_LOGGERS,
    MCPConnectionErrorFilter,
    configure_mcp_connection_filter,
)


def _make_record(level: int, msg: str, exc: Exception | None = None) -> logging.LogRecord:
    exc_info = (type(exc), exc, None) if exc is not None else None
    return logging.LogRecord(
        name="mcp",
        level=level,
        pathname=__file__,
        lineno=1,
        msg=msg,
        args=(),
        exc_info=exc_info,
    )


@pytest.mark.parametrize(
    "message",
    [
        "Client disconnected unexpectedly",
        "Connection reset by peer during stream",
        "Broken pipe while writing response",
    ],
)
def test_filter_downgrades_expected_disconnect_errors_to_debug(message: str) -> None:
    conn_filter = MCPConnectionErrorFilter()
    record = _make_record(logging.ERROR, message)

    assert conn_filter.filter(record) is True
    assert record.levelno == logging.DEBUG
    assert record.levelname == "DEBUG"


def test_filter_downgrades_disconnect_exception_text_to_debug() -> None:
    conn_filter = MCPConnectionErrorFilter()
    record = _make_record(
        logging.ERROR,
        "Unhandled ASGI write error",
        exc=ConnectionResetError("Connection reset by peer"),
    )

    assert conn_filter.filter(record) is True
    assert record.levelno == logging.DEBUG
    assert record.levelname == "DEBUG"


def test_filter_preserves_unexpected_error_level() -> None:
    conn_filter = MCPConnectionErrorFilter()
    record = _make_record(logging.ERROR, "Database connection pool exhausted")

    assert conn_filter.filter(record) is True
    assert record.levelno == logging.ERROR
    assert record.levelname == "ERROR"


def test_configure_mcp_connection_filter_attaches_and_removes() -> None:
    try:
        configure_mcp_connection_filter(True)
        configure_mcp_connection_filter(True)  # idempotent
        for name in MCP_CONNECTION_FILTER_LOGGERS:
            filters = [
                f for f in logging.getLogger(name).filters if isinstance(f, MCPConnectionErrorFilter)
            ]
            assert len(filters) == 1

        configure_mcp_connection_filter(False)
        for name in MCP_CONNECTION_FILTER_LOGGERS:
            filters = [
                f for f in logging.getLogger(name).filters if isinstance(f, MCPConnectionErrorFilter)
            ]
            assert len(filters) == 0
    finally:
        configure_mcp_connection_filter(False)


def test_settings_enable_mcp_connection_filter_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings().ENABLE_MCP_CONNECTION_FILTER is True
    monkeypatch.setenv("ENABLE_MCP_CONNECTION_FILTER", "false")
    assert Settings().ENABLE_MCP_CONNECTION_FILTER is False
