# Jinja2 Security Utilities

`template_mcp_server.utils.jinja2_security` provides defense-in-depth helpers against Server-Side Template Injection (SSTI) and Cross-Site Scripting (XSS) when working with Jinja2 templates.

## Configuration

Set `ENABLE_JINJA2_SECURITY` in the environment or `.env` (default: `True`):

```env
ENABLE_JINJA2_SECURITY=True
```

> **Security Warning:** Only set `ENABLE_JINJA2_SECURITY=False` for local debugging with strictly trusted input. Disabling it skips delimiter escaping, query validation, and Jinja2 sandboxing.

## Available Helpers

- `escape_jinja2_delimiters(text)`: Escapes `{{`, `}}`, `{%`, `%}`, `{#`, and `#}` when `ENABLE_JINJA2_SECURITY` is enabled.
- `validate_user_query_for_jinja2(query)`: Logs a warning and raises `ValueError` if any Jinja2 delimiter is present in `query` while `ENABLE_JINJA2_SECURITY` is enabled.
- `get_secure_jinja2_env()`: Returns a `jinja2.sandbox.SandboxedEnvironment` with `autoescape=True` when `ENABLE_JINJA2_SECURITY` is enabled (or a standard `jinja2.Environment(autoescape=True)` when disabled).
