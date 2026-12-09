"""Logging terstruktur ke stdout, satu baris per event."""

import logging
import re
import sys

_SECRET_HEADER = re.compile(
    r"(x-confirm-password['\"]?\s*[:=,]\s*b?['\"]?)[^\s'\",)}\]]+", re.IGNORECASE
)


class RedactSecretsFilter(logging.Filter):
    """Jaring pengaman: nilai header X-Confirm-Password tidak boleh tampil di log mana pun."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        if "x-confirm-password" in msg.lower():
            record.msg, record.args = _SECRET_HEADER.sub(r"\1[REDACTED]", msg), None
        return True


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RedactSecretsFilter())
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s"
        )
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    # SDK Gemini mencatat "AFC is enabled ..." di level INFO: tidak berguna di sini.
    logging.getLogger("google_genai").setLevel(logging.WARNING)
