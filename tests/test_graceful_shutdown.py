"""Tests for graceful shutdown signal handling and lifespan cleanup."""

import signal
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from template_mcp_server.src import api, main
from template_mcp_server.src.settings import Settings


class ClosedResourceError(Exception):
    """Test stand-in matching anyio.ClosedResourceError by class name."""


def test_graceful_shutdown_settings_defaults_and_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    defaults = Settings()
    assert defaults.ENABLE_GRACEFUL_SHUTDOWN is True
    assert defaults.SHUTDOWN_TIMEOUT_SECONDS == 30

    monkeypatch.setenv("ENABLE_GRACEFUL_SHUTDOWN", "false")
    monkeypatch.setenv("SHUTDOWN_TIMEOUT_SECONDS", "15")
    custom = Settings()
    assert custom.ENABLE_GRACEFUL_SHUTDOWN is False
    assert custom.SHUTDOWN_TIMEOUT_SECONDS == 15


def test_register_shutdown_handlers_respects_feature_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(main.settings, "ENABLE_GRACEFUL_SHUTDOWN", False)
    assert main.register_shutdown_handlers() == []

    monkeypatch.setattr(main.settings, "ENABLE_GRACEFUL_SHUTDOWN", True)
    prev_int = signal.getsignal(signal.SIGINT)
    prev_term = signal.getsignal(signal.SIGTERM) if hasattr(signal, "SIGTERM") else None
    try:
        callback = MagicMock()
        registered = main.register_shutdown_handlers(on_shutdown=callback)
        assert int(signal.SIGINT) in registered
        if hasattr(signal, "SIGTERM"):
            assert int(signal.SIGTERM) in registered
            handler = signal.getsignal(signal.SIGTERM)
            assert callable(handler)
            handler(int(signal.SIGTERM), None)
            callback.assert_called_once()
    finally:
        signal.signal(signal.SIGINT, prev_int)
        if prev_term is not None:
            signal.signal(signal.SIGTERM, prev_term)


@pytest.mark.asyncio
async def test_lifespan_handles_closed_resource_error_and_cleans_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @asynccontextmanager
    async def _failing_mcp_lifespan(_app):
        yield
        raise ClosedResourceError("stream closed")

    cleanup_mock = AsyncMock()
    debug_spy = MagicMock()
    monkeypatch.setattr(
        api, "mcp_app", SimpleNamespace(lifespan=_failing_mcp_lifespan)
    )
    monkeypatch.setattr(api.settings, "ENABLE_AUTH", False)
    monkeypatch.setattr(api.settings, "ENABLE_GRACEFUL_SHUTDOWN", True)
    monkeypatch.setattr(api.settings, "SHUTDOWN_TIMEOUT_SECONDS", 5)
    monkeypatch.setattr(api.logger, "debug", debug_spy)

    with patch("template_mcp_server.src.oauth.service.cleanup_storage", cleanup_mock):
        async with api.lifespan(api.app):
            pass

    debug_spy.assert_called()
    cleanup_mock.assert_awaited_once()
