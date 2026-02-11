"""Structured logging with correlation IDs."""

from __future__ import annotations

import contextvars
import logging
import re

from pythonjsonlogger import jsonlogger

_correlation_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "correlation_id", default=None
)


def set_correlation_id(value: str | None) -> None:
    _correlation_id.set(value)


def get_correlation_id() -> str | None:
    return _correlation_id.get()


class CorrelationIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D401
        record.correlation_id = get_correlation_id()
        return True


_AUTH_BEARER_RE = re.compile(r"(?i)(authorization\s*:\s*bearer\s+)(\S+)")
_ACCESS_TOKEN_PARAM_RE = re.compile(r"(?i)(access_token=)([^&\s]+)")
# Common Meta access token prefix. Use a minimum length to reduce false positives.
_META_TOKEN_RE = re.compile(r"\bEAA[0-9A-Za-z]{10,}\b")


def redact_secrets(text: str) -> str:
    """Best-effort redaction for secrets in logs.

    Important: this is defense-in-depth. The primary strategy is to never log secrets.
    """

    redacted = _AUTH_BEARER_RE.sub(r"\1[REDACTED]", text)
    redacted = _ACCESS_TOKEN_PARAM_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _META_TOKEN_RE.sub("[REDACTED]", redacted)
    return redacted


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D401
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: redact_secrets(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }

        # Also redact extra fields.
        for key, value in list(record.__dict__.items()):
            if isinstance(value, str):
                record.__dict__[key] = redact_secrets(value)
        return True


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    formatter = jsonlogger.JsonFormatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s %(correlation_id)s"
    )
    handler.setFormatter(formatter)
    handler.addFilter(RedactionFilter())

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers = [handler]
    root.addFilter(CorrelationIdFilter())
    root.addFilter(RedactionFilter())

    # Never log full HTTP request lines at INFO; they can include secrets in query params.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.addFilter(CorrelationIdFilter())
    logger.addFilter(RedactionFilter())
    return logger
