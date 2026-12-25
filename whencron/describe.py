"""Turning a parsed expression back into a sentence."""

from __future__ import annotations

from .parse import BOUNDS, Cron, DOW, HOUR, MINUTE, MONTH

MONTH_NAMES = ["", "January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]
DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def _join(items) -> str:
    items = list(items)
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def _ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix}"


def _step_of(values, index) -> int | None:
    """The n in */n, if the set is exactly an evenly spaced full sweep."""
    low, high = BOUNDS[index]
    ordered = sorted(values)
    if len(ordered) < 2 or ordered[0] != low:
        return None
    step = ordered[1] - ordered[0]
    if step < 2:
        return None
    return step if ordered == list(range(low, high + 1, step)) else None


def _runs(values) -> list:
    """Collapse a sorted set into contiguous runs."""
    ordered = sorted(values)
    out = []
    for value in ordered:
        if out and value == out[-1][1] + 1:
            out[-1][1] = value
        else:
            out.append([value, value])
    return out


def _time_phrase(cron: Cron) -> str:
    minutes, hours = sorted(cron.minute.values), sorted(cron.hour.values)

    if not cron.minute.restricted and not cron.hour.restricted:
        return "Every minute"

    minute_step = _step_of(cron.minute.values, MINUTE)
    if not cron.hour.restricted:
        if minute_step:
            return f"Every {minute_step} minutes"
        if len(minutes) == 1:
            return f"At {minutes[0]} minutes past every hour"
        return f"At {_join(str(m) for m in minutes)} minutes past every hour"

    hour_step = _step_of(cron.hour.values, HOUR)
    if not cron.minute.restricted:
        if hour_step:
            return f"Every minute of every {hour_step}th hour"
        return f"Every minute between {hours[0]:02d}:00 and {hours[-1]:02d}:59"

    if len(minutes) * len(hours) <= 6:
        stamps = [f"{h:02d}:{m:02d}" for h in hours for m in minutes]
        return f"At {_join(stamps)}"

    when = []
    if minute_step:
        when.append(f"every {minute_step} minutes")
    else:
        when.append(f"at {_join(str(m) for m in minutes)} minutes past")
    runs = _runs(hours)
    if len(runs) == 1 and runs[0][0] != runs[0][1]:
        when.append(f"between {runs[0][0]:02d}:00 and {runs[0][1]:02d}:59")
    else:
        when.append(f"of hour {_join(str(h) for h in hours)}")
    return "At " + " ".join(when) if not minute_step else \
        f"Every {minute_step} minutes {when[1]}"


def _day_phrase(cron: Cron) -> str:
    dom_restricted = cron.dom.restricted
    dow_restricted = cron.dow.restricted

    dom_text = _join(_ordinal(d) for d in sorted(cron.dom.values))
    dow_runs = _runs(cron.dow.values)
    if len(dow_runs) == 1 and dow_runs[0][0] != dow_runs[0][1]:
        dow_text = f"{DAY_NAMES[dow_runs[0][0]]} to {DAY_NAMES[dow_runs[0][1]]}"
    else:
        dow_text = _join(DAY_NAMES[d] for d in sorted(cron.dow.values))

    if dom_restricted and dow_restricted:
        # Spelled out, because this is the behaviour people are surprised by.
        return (f"on the {dom_text} of the month, and also on every {dow_text} "
                "(cron matches either one, not both)")
    if dom_restricted:
        return f"on the {dom_text} of the month"
    if dow_restricted:
        return f"on {dow_text}"
    return ""


def describe(cron: Cron) -> str:
    pieces = [_time_phrase(cron)]

    day = _day_phrase(cron)
    if day:
        pieces.append(day)

    if cron.month.restricted:
        pieces.append("in " + _join(MONTH_NAMES[m] for m in sorted(cron.month.values)))

    return " ".join(pieces) + "."
