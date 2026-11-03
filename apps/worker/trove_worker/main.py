"""Entry point for the worker process (`trove-worker`)."""

from __future__ import annotations

import argparse
import logging


def main() -> None:
    parser = argparse.ArgumentParser(description="Trove hosted-platform worker.")
    parser.add_argument("--once", action="store_true", help="drain the run queue and exit")
    args = parser.parse_args()

    if not args.once:
        from trove_worker.loop import run_forever

        run_forever()
        return

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    from trove_worker.db import connect, database_url

    if not database_url():
        print("DATABASE_URL not set; nothing to drain.")
        return
    from trove_worker.loop import drain_once

    conn = connect()
    try:
        count = drain_once(conn)
    finally:
        conn.close()
    print(f"drained {count} run(s)")


if __name__ == "__main__":
    main()
