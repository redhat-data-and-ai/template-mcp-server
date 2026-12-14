"""Jinja2 security utilities to prevent Server-Side Template Injection (SSTI)."""

import os
from typing import Optional

from jinja2 import Environment
from jinja2.sandbox import SandboxedEnvironment

from template_mcp_server.src.settings import settings
from template_mcp_server.utils.pylogger import get_python_logger

logger = get_python_logger()

_JINJA2_DELIMITERS: tuple[tuple[str, str], ...] = (
    ("{{", "&#123;&#123;"),
    ("}}", "&#125;&#125;"),
    ("{%", "&#123;%"),
    ("%}", "%&#125;"),
    ("{#", "&#123;#"),
    ("#}", "#&#125;"),
)

_FALSE_VALUES = frozenset({"0", "false", "no", "off"})


def is_jinja2_security_enabled() -> bool:
    """Return whether Jinja2 security checks are enabled.

    Checks the ``ENABLE_JINJA2_SECURITY`` environment variable first so runtime
    overrides take effect immediately, falling back to ``settings.ENABLE_JINJA2_SECURITY``.
    """
    env_val = os.environ.get("ENABLE_JINJA2_SECURITY")
    if env_val is not None:
        return env_val.strip().lower() not in _FALSE_VALUES
    return bool(settings.ENABLE_JINJA2_SECURITY)


def escape_jinja2_delimiters(text: str) -> str:
    """Escape Jinja2 template delimiters in untrusted text.

    Replaces ``{{``, ``}}``, ``{%``, ``%}``, ``{#``, and ``#}`` with HTML
    numeric character references when ``ENABLE_JINJA2_SECURITY`` is enabled so
    they cannot be interpreted as Jinja2 syntax.

    Args:
        text: Input string that may contain template delimiters.

    Returns:
        Escaped string when security is enabled, or the original string when
        ``ENABLE_JINJA2_SECURITY`` is disabled.
    """
    if not is_jinja2_security_enabled():
        return text

    escaped = text
    for delimiter, replacement in _JINJA2_DELIMITERS:
        escaped = escaped.replace(delimiter, replacement)
    return escaped


def validate_user_query_for_jinja2(query: str) -> str:
    """Validate that a user query does not contain Jinja2 template delimiters.

    Logs a warning and raises ``ValueError`` if any Jinja2 delimiter
    (``{{``, ``}}``, ``{%``, ``%}``, ``{#``, ``#}``) is detected while
    ``ENABLE_JINJA2_SECURITY`` is enabled.

    Args:
        query: User-provided query or input string.

    Returns:
        The validated query string.

    Raises:
        ValueError: If potential Jinja2 template injection delimiters are found.
    """
    if not is_jinja2_security_enabled():
        return query

    matched = [delim for delim, _ in _JINJA2_DELIMITERS if delim in query]
    if matched:
        logger.warning(
            "Blocked potential Jinja2 template injection attempt",
            delimiters=matched,
        )
        raise ValueError(
            f"Potentially unsafe Jinja2 template delimiters detected: {', '.join(matched)}"
        )
    return query


def get_secure_jinja2_env(
    *,
    autoescape: Optional[bool] = None,
    **kwargs: object,
) -> Environment:
    """Create a Jinja2 Environment configured with safe defaults.

    Always enforces ``autoescape=True``. When ``ENABLE_JINJA2_SECURITY`` is
    enabled, returns a ``SandboxedEnvironment`` to restrict access to unsafe
    attributes and callables.

    Args:
        autoescape: Ignored if False when security is enabled; ``True`` is enforced.
        **kwargs: Additional keyword arguments passed to the Jinja2 Environment.

    Returns:
        Configured ``jinja2.Environment`` instance with ``autoescape=True``.
    """
    if autoescape is False and is_jinja2_security_enabled():
        logger.warning("Overriding autoescape=False to True because ENABLE_JINJA2_SECURITY is enabled")

    kwargs.pop("autoescape", None)
    if is_jinja2_security_enabled():
        return SandboxedEnvironment(autoescape=True, **kwargs)
    return Environment(autoescape=True, **kwargs)  # type: ignore[arg-type]
