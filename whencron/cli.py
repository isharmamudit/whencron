"""Command line entry point."""

from __future__ import annotations

import argparse
from datetime import datetime

from .describe import describe
from .parse import CronError, parse
from .schedule import next_runs

__version__ = "1.0.0"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="whencron",
        description="Say what a cron expression means, and when it next runs.")
    parser.add_argument("expression", help="a 5-field cron expression, or @daily and friends")
    parser.add_argument("-n", "--next", type=int, default=5, metavar="N",
                        help="how many upcoming runs to show (default 5)")
    parser.add_argument("--from", dest="start", metavar="ISO",
                        help="count from this time instead of now, e.g. 2026-01-01T00:00")
    parser.add_argument("--quiet", action="store_true", help="print only the sentence")
    parser.add_argument("--version", action="version", version=f"whencron {__version__}")
    args = parser.parse_args(argv)

    try:
        cron = parse(args.expression)
    except CronError as exc:
        print(f"error: {exc}")
        return 1

    print(describe(cron))
    if args.quiet:
        return 0

    start = datetime.now()
    if args.start:
        try:
            start = datetime.fromisoformat(args.start)
        except ValueError:
            print(f"error: {args.start!r} is not an ISO timestamp")
            return 1

    try:
        runs = next_runs(cron, start, args.next)
    except CronError as exc:
        print(f"\nerror: {exc}")
        return 1

    print(f"\nNext {len(runs)} from {start:%Y-%m-%d %H:%M}:")
    for moment in runs:
        print(f"  {moment:%a %Y-%m-%d %H:%M}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
