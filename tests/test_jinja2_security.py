"""Unit tests for Jinja2 security utilities."""

from unittest.mock import patch

import pytest
from jinja2 import Environment
from jinja2.sandbox import SandboxedEnvironment

from template_mcp_server.utils.jinja2_security import (
    escape_jinja2_delimiters,
    get_secure_jinja2_env,
    is_jinja2_security_enabled,
    validate_user_query_for_jinja2,
)


class TestJinja2Security:
    """Tests for SSTI prevention helpers and feature flag."""

    def test_security_enabled_by_default(self, monkeypatch):
        monkeypatch.delenv("ENABLE_JINJA2_SECURITY", raising=False)
        assert is_jinja2_security_enabled() is True

    @pytest.mark.parametrize("raw", ["false", "False", "0", "no", "off"])
    def test_security_can_be_disabled_via_env(self, monkeypatch, raw):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", raw)
        assert is_jinja2_security_enabled() is False

    @pytest.mark.parametrize(
        "payload",
        [
            "{{ 7 * 7 }}",
            "{{ config.items() }}",
            "prefix }} suffix",
            "{% print(1) %}",
            "prefix %} suffix",
            "{# comment #}",
            "prefix #} suffix",
        ],
    )
    def test_escape_jinja2_delimiters_neutralizes_delimiters(self, monkeypatch, payload):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "True")
        escaped = escape_jinja2_delimiters(payload)
        for delim in ("{{", "}}", "{%", "%}", "{#", "#}"):
            assert delim not in escaped

        # Rendering the escaped text in Jinja2 must not evaluate expressions
        env = get_secure_jinja2_env()
        rendered = env.from_string(escaped).render()
        assert "49" not in rendered

    def test_escape_jinja2_delimiters_noop_when_disabled(self, monkeypatch):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "False")
        payload = "{{ 7 * 7 }}"
        assert escape_jinja2_delimiters(payload) == payload

    @pytest.mark.parametrize(
        "delimiter",
        ["{{", "}}", "{%", "%}", "{#", "#}"],
    )
    def test_validate_user_query_raises_and_logs_warning(self, monkeypatch, delimiter):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "True")
        query = f"hello {delimiter} world"

        with patch("template_mcp_server.utils.jinja2_security.logger") as mock_logger:
            with pytest.raises(ValueError, match="Potentially unsafe Jinja2"):
                validate_user_query_for_jinja2(query)

            mock_logger.warning.assert_called_once()

    def test_validate_user_query_allows_safe_text(self, monkeypatch):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "True")
        query = "Search for Python MCP server examples"
        assert validate_user_query_for_jinja2(query) == query

    def test_validate_user_query_allows_delimiters_when_disabled(self, monkeypatch):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "False")
        query = "{{ 7 * 7 }}"
        assert validate_user_query_for_jinja2(query) == query

    def test_get_secure_jinja2_env_enforces_autoescape_and_sandbox(self, monkeypatch):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "True")
        env = get_secure_jinja2_env(autoescape=False)
        assert isinstance(env, SandboxedEnvironment)
        assert env.autoescape is True
        assert env.from_string("{{ val }}").render(val="<script>x</script>") == "&lt;script&gt;x&lt;/script&gt;"

    def test_get_secure_jinja2_env_when_disabled_keeps_autoescape(self, monkeypatch):
        monkeypatch.setenv("ENABLE_JINJA2_SECURITY", "False")
        env = get_secure_jinja2_env()
        assert isinstance(env, Environment)
        assert not isinstance(env, SandboxedEnvironment)
        assert env.autoescape is True
