"""Logging terstruktur ke stdout, satu baris per event."""
import logging
import sys


def setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s")
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    # SDK Gemini mencatat "AFC is enabled ..." di level INFO: tidak berguna di sini.
    logging.getLogger("google_genai").setLevel(logging.WARNING)
