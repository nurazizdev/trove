"""Entry point for the worker process (`trove-worker`)."""

from __future__ import annotations


def main() -> None:
    from trove_worker.loop import run_forever

    run_forever()


if __name__ == "__main__":
    main()
