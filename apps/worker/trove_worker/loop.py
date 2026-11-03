"""Worker loop: claim queued runs with FOR UPDATE SKIP LOCKED and execute them.

Phase 0 placeholder: waits for the database and idles. The real loop arrives in Phase 4.
"""

from __future__ import annotations

import logging
import os
import time

log = logging.getLogger("trove.worker")


def run_forever(poll_seconds: float = 2.0) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    url = os.environ.get("DATABASE_URL", "")
    log.info("worker started (database configured: %s)", bool(url))
    while True:
        time.sleep(poll_seconds)
