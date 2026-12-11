"""Request-scoped correlation ID context."""

from contextvars import ContextVar

_correlation_id_ctx: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def set_correlation_id(correlation_id: str | None) -> None:
    """Bind correlation ID to the current execution context."""
    _correlation_id_ctx.set(correlation_id)


def get_correlation_id() -> str | None:
    """Return the active correlation ID if set."""
    return _correlation_id_ctx.get()
