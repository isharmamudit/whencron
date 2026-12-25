"""Parsing a crontab expression into matchable field sets."""

from __future__ import annotations

from dataclasses import dataclass

MINUTE, HOUR, DOM, MONTH, DOW = range(5)

NAMES = {
    MONTH: {n: i + 1 for i, n in enumerate(
        "jan feb mar apr may jun jul aug sep oct nov dec".split())},
    DOW: {n: i for i, n in enumerate("sun mon tue wed thu fri sat".split())},
}

BOUNDS = {MINUTE: (0, 59), HOUR: (0, 23), DOM: (1, 31), MONTH: (1, 12), DOW: (0, 7)}
FIELD_NAMES = {MINUTE: "minute", HOUR: "hour", DOM: "day of month",
               MONTH: "month", DOW: "day of week"}

SHORTCUTS = {
    "@yearly": "0 0 1 1 *", "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *", "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *", "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


class CronError(ValueError):
    """A cron expression that cannot be parsed, with the field named."""


@dataclass
class Field:
    values: frozenset
    restricted: bool          # False when the field was a bare "*"
    source: str


@dataclass
class Cron:
    minute: Field
    hour: Field
    dom: Field
    month: Field
    dow: Field
    source: str

    @property
    def fields(self):
        return (self.minute, self.hour, self.dom, self.month, self.dow)


def _expand(part: str, index: int) -> set:
    low, high = BOUNDS[index]
    step = 1
    body = part

    if "/" in part:
        body, _, raw_step = part.partition("/")
        if not raw_step.isdigit() or int(raw_step) == 0:
            raise CronError(f"{FIELD_NAMES[index]}: {raw_step!r} is not a usable step")
        step = int(raw_step)

    if body == "*":
        start, end = low, high
    elif "-" in body.lstrip("-"):
        start_raw, _, end_raw = body.partition("-")
        start, end = _value(start_raw, index), _value(end_raw, index)
        if start > end:
            raise CronError(
                f"{FIELD_NAMES[index]}: range {body!r} runs backwards")
    else:
        start = _value(body, index)
        # "5/10" means "from 5 to the top of the range, every 10" in Vixie
        # cron, while a bare "5" means only 5.
        end = high if "/" in part else start

    return set(range(start, end + 1, step))


def _value(token: str, index: int) -> int:
    token = token.strip().lower()
    if not token:
        raise CronError(f"{FIELD_NAMES[index]}: empty value")
    if token in NAMES.get(index, {}):
        return NAMES[index][token]
    if not token.isdigit():
        raise CronError(f"{FIELD_NAMES[index]}: {token!r} is not a number or a known name")
    number = int(token)
    low, high = BOUNDS[index]
    if not low <= number <= high:
        raise CronError(f"{FIELD_NAMES[index]}: {number} is outside {low}-{high}")
    return number


def parse(expression: str) -> Cron:
    text = expression.strip()
    if not text:
        raise CronError("the expression is empty")
    if text.lower() in SHORTCUTS:
        text = SHORTCUTS[text.lower()]

    parts = text.split()
    if len(parts) != 5:
        raise CronError(
            f"expected 5 fields, found {len(parts)}: "
            "minute, hour, day of month, month, day of week")

    built = []
    for index, part in enumerate(parts):
        values: set = set()
        for piece in part.split(","):
            if not piece:
                raise CronError(f"{FIELD_NAMES[index]}: empty item in {part!r}")
            values |= _expand(piece, index)
        if index == DOW:
            # Both 0 and 7 mean Sunday; normalise so matching only sees 0.
            if 7 in values:
                values = (values - {7}) | {0}
        built.append(Field(frozenset(values), part != "*", part))

    return Cron(*built, source=expression.strip())
