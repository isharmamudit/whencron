# whencron

Tells you what a cron expression means, and when it will actually run.

```console
$ whencron "*/15 9-17 * * 1-5"
Every 15 minutes between 09:00 and 17:59 on Monday to Friday.

Next 5 from 2026-12-25 10:30:
  Fri 2026-12-25 10:45
  Fri 2026-12-25 11:00
  Fri 2026-12-25 11:15
  Fri 2026-12-25 11:30
  Fri 2026-12-25 11:45
```

Pure Python, no dependencies, one file per job. Clone it and run
`python3 -m whencron "<expression>"`.

## The rule that catches people

When **both** day-of-month and day-of-week are restricted, cron fires if
**either** matches. They are OR-ed, not AND-ed. So this does not mean "the
first of the month, if it's a Monday":

```console
$ whencron "0 9 1 * MON" -n 3
At 09:00 on the 1st of the month, and also on every Monday
(cron matches either one, not both).

Next 3 from 2026-12-25 10:30:
  Mon 2026-12-28 09:00
  Fri 2027-01-01 09:00     <- the 1st, and not a Monday
  Mon 2027-01-04 09:00
```

It runs on *every* Monday and on *every* 1st — roughly five times as often as
people expect. `whencron` says so in the sentence rather than leaving you to
notice it in the dates.

When only one of the two fields is restricted, only that one has to match,
which is why the rule is easy to miss: it behaves intuitively until the day
you constrain both.

## Other things it gets right

- **`15/30` is not `*/30`.** A bare value before a step means "from here
  onwards": `15/30` is minutes 15 and 45, not 0 and 30.
- **`0` and `7` are both Sunday.**
- **Impossible dates are named, not hung on.** `0 0 30 2 *` reports that it
  never fires instead of searching forever.
- **Rare ones still resolve.** `0 0 29 2 *` correctly gives 29 Feb 2028, then
  2032.
- **Errors say which field.** `60 * * * *` →
  `error: minute: 60 is outside 0-59`.

## Testing

25 tests, standard library only. The one worth mentioning is differential:
finding the next run skips whole months, days and hours rather than testing
every minute, and skipping ahead is exactly where an off-by-one hides. So the
fast search is checked against a plain minute-by-minute scan across fourteen
expressions and three start times, including a leap-year boundary and the
last minute of a year — they have to agree exactly.

```bash
python3 -m unittest discover -s tests -t .
```

## Supported syntax

Five fields — minute, hour, day of month, month, day of week — with `*`,
lists (`1,15`), ranges (`9-17`), steps (`*/15`, `9-17/2`, `15/30`), and names
(`JAN`, `MON`). Plus `@yearly`, `@annually`, `@monthly`, `@weekly`, `@daily`,
`@midnight`, `@hourly`.

Not supported: seconds or year fields, `L`, `W`, `#` and `?` from the Quartz
dialect, and timezones — everything is naive local time.

```
whencron/
  parse.py      expression -> field sets, with errors that name the field
  schedule.py   matching, and the next-run search
  describe.py   field sets -> an English sentence
  cli.py        the command line
```

---

Day 11 of a 365-day build streak. MIT licensed.
