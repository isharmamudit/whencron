"""Working out when a cron expression actually fires."""

from __future__ import annotations

from datetime import datetime, timedelta

from .parse import Cron, CronError

HORIZON_DAYS = 366 * 9  # two leap days fit inside this


def day_matches(cron: Cron, moment: datetime) -> bool:
    """Whether this date passes the day-of-month and day-of-week fields.

    This is the rule almost everyone gets wrong.  When **both** fields are
    restricted, cron fires if **either** matches - they are OR-ed, not
    AND-ed.  So ``0 0 1 * MON`` runs on the first of the month *and* on every
    Monday, not only on Mondays that fall on the first.  When just one of the
    two is restricted, only that one has to match.
    """
    # Python counts Monday as 0; cron counts Sunday as 0.
    cron_dow = (moment.weekday() + 1) % 7
    dom_ok = moment.day in cron.dom.values
    dow_ok = cron_dow in cron.dow.values

    if cron.dom.restricted and cron.dow.restricted:
        return dom_ok or dow_ok
    if cron.dom.restricted:
        return dom_ok
    if cron.dow.restricted:
        return dow_ok
    return True


def matches(cron: Cron, moment: datetime) -> bool:
    return (moment.minute in cron.minute.values
            and moment.hour in cron.hour.values
            and moment.month in cron.month.values
            and day_matches(cron, moment))


def _start_of_next_month(moment: datetime) -> datetime:
    year, month = moment.year, moment.month
    if month == 12:
        year, month = year + 1, 1
    else:
        month += 1
    return datetime(year, month, 1)


def next_runs(cron: Cron, after: datetime, count: int = 5) -> list:
    """The next ``count`` firings strictly after ``after``.

    Whole months, days and hours are skipped when their field cannot match,
    rather than testing every minute.  A sparse expression such as
    ``0 0 29 2 *`` would otherwise mean stepping through two million minutes
    to find one answer.
    """
    moment = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
    limit = after + timedelta(days=HORIZON_DAYS)
    found = []

    while len(found) < count:
        if moment > limit:
            if found:
                # It fires, just not often enough: 29 February only comes
                # round every four years, so asking for several runs can
                # outrun the search window even though the expression is fine.
                raise CronError(
                    f"{cron.source!r} fires only {len(found)} time(s) in the next "
                    f"nine years, fewer than the {count} asked for")
            raise CronError(
                f"{cron.source!r} never fires: no match in the next nine years. "
                "The date is probably impossible, like 30 February")
        if moment.month not in cron.month.values:
            moment = _start_of_next_month(moment)
            continue
        if not day_matches(cron, moment):
            moment = (moment + timedelta(days=1)).replace(hour=0, minute=0)
            continue
        if moment.hour not in cron.hour.values:
            moment = (moment + timedelta(hours=1)).replace(minute=0)
            continue
        if moment.minute not in cron.minute.values:
            moment += timedelta(minutes=1)
            continue
        found.append(moment)
        moment += timedelta(minutes=1)
    return found


def next_runs_by_scanning(cron: Cron, after: datetime, count: int = 5,
                          horizon_days: int = 400) -> list:
    """The same answer found the slow, obvious way.

    Only used by the tests: the fast version above skips ahead, and skipping
    is exactly where an off-by-one hides, so it is checked against a plain
    minute-by-minute scan.
    """
    moment = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
    limit = after + timedelta(days=horizon_days)
    found = []
    while moment <= limit and len(found) < count:
        if matches(cron, moment):
            found.append(moment)
        moment += timedelta(minutes=1)
    return found
