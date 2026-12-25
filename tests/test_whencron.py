import unittest
from datetime import datetime

from whencron.describe import describe
from whencron.parse import CronError, parse
from whencron.schedule import day_matches, matches, next_runs, next_runs_by_scanning

NOW = datetime(2026, 12, 25, 10, 30)


class TestParse(unittest.TestCase):
    def test_fields(self):
        cron = parse("*/15 9-17 * * 1-5")
        self.assertEqual(sorted(cron.minute.values), [0, 15, 30, 45])
        self.assertEqual(sorted(cron.hour.values), list(range(9, 18)))
        self.assertEqual(sorted(cron.dow.values), [1, 2, 3, 4, 5])

    def test_star_is_not_restricted(self):
        cron = parse("0 0 * * *")
        self.assertTrue(cron.minute.restricted)
        self.assertFalse(cron.dom.restricted)

    def test_names(self):
        cron = parse("0 0 * JAN,jun SUN")
        self.assertEqual(sorted(cron.month.values), [1, 6])
        self.assertEqual(sorted(cron.dow.values), [0])

    def test_seven_is_sunday(self):
        self.assertEqual(sorted(parse("0 0 * * 7").dow.values), [0])
        self.assertEqual(sorted(parse("0 0 * * 0,7").dow.values), [0])

    def test_shortcuts(self):
        self.assertEqual(parse("@daily").minute.values, parse("0 0 * * *").minute.values)
        self.assertEqual(sorted(parse("@hourly").minute.values), [0])

    def test_bare_value_with_step(self):
        """Vixie cron reads 15/30 as "from 15 onwards, every 30"."""
        self.assertEqual(sorted(parse("15/30 * * * *").minute.values), [15, 45])

    def test_lists(self):
        self.assertEqual(sorted(parse("0,30 * * * *").minute.values), [0, 30])

    def test_errors_name_the_field(self):
        for bad, needle in [
            ("", "empty"),
            ("* * * *", "5 fields"),
            ("60 * * * *", "minute"),
            ("* 24 * * *", "hour"),
            ("* * 32 * *", "day of month"),
            ("* * * 13 *", "month"),
            ("* * * * 9", "day of week"),
            ("5-1 * * * *", "backwards"),
            ("*/0 * * * *", "step"),
            ("nope * * * *", "minute"),
        ]:
            with self.assertRaises(CronError, msg=bad) as caught:
                parse(bad)
            self.assertIn(needle, str(caught.exception), bad)


class TestDayRule(unittest.TestCase):
    """Day-of-month and day-of-week are OR-ed when both are restricted."""

    def test_or_when_both_restricted(self):
        cron = parse("0 9 1 * MON")
        self.assertTrue(day_matches(cron, datetime(2027, 1, 1, 9)))    # the 1st, a Friday
        self.assertTrue(day_matches(cron, datetime(2026, 12, 28, 9)))  # a Monday, not the 1st
        self.assertFalse(day_matches(cron, datetime(2026, 12, 30, 9)))

    def test_and_is_wrong(self):
        """A run that only an OR produces, pinned so a regression is loud."""
        runs = next_runs(parse("0 9 1 * MON"), NOW, 3)
        self.assertEqual(runs[0], datetime(2026, 12, 28, 9, 0))
        self.assertEqual(runs[1], datetime(2027, 1, 1, 9, 0))

    def test_only_dom_restricted(self):
        cron = parse("0 0 15 * *")
        self.assertTrue(day_matches(cron, datetime(2026, 12, 15)))
        self.assertFalse(day_matches(cron, datetime(2026, 12, 16)))

    def test_only_dow_restricted(self):
        cron = parse("0 0 * * SAT")
        self.assertTrue(day_matches(cron, datetime(2026, 12, 26)))
        self.assertFalse(day_matches(cron, datetime(2026, 12, 25)))

    def test_sunday_maps_correctly(self):
        cron = parse("0 0 * * 0")
        self.assertTrue(day_matches(cron, datetime(2026, 12, 27)))  # a Sunday


class TestNextRuns(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(next_runs(parse("*/15 * * * *"), NOW, 2),
                         [datetime(2026, 12, 25, 10, 45), datetime(2026, 12, 25, 11, 0)])

    def test_strictly_after(self):
        """A run exactly at the start time is in the past, not the future."""
        start = datetime(2026, 12, 25, 10, 0)
        self.assertEqual(next_runs(parse("0 * * * *"), start, 1),
                         [datetime(2026, 12, 25, 11, 0)])

    def test_leap_day(self):
        runs = next_runs(parse("0 0 29 2 *"), NOW, 2)
        self.assertEqual(runs, [datetime(2028, 2, 29), datetime(2032, 2, 29)])

    def test_impossible_date_is_rejected(self):
        with self.assertRaises(CronError) as caught:
            next_runs(parse("0 0 30 2 *"), NOW, 1)
        self.assertIn("never fires", str(caught.exception))

    def test_too_few_runs_says_so(self):
        with self.assertRaises(CronError) as caught:
            next_runs(parse("0 0 29 2 *"), NOW, 5)
        self.assertIn("fires only", str(caught.exception))

    def test_year_boundary(self):
        start = datetime(2026, 12, 31, 23, 59)
        self.assertEqual(next_runs(parse("0 0 1 1 *"), start, 1), [datetime(2027, 1, 1)])

    def test_agrees_with_a_plain_scan(self):
        """The fast search skips whole months, days and hours; the slow one
        checks every single minute.  They must not disagree."""
        expressions = [
            "* * * * *", "*/15 9-17 * * 1-5", "0 0 * * *", "30 3 * * 0",
            "0 9 1 * MON", "0 12 1,15 * *", "*/7 * * * *", "0 0 1 * *",
            "59 23 * * 6", "15 14 * JAN,JUN *", "0 */6 * * *", "@weekly",
            "0 0 31 * *", "*/2 0-3 * * 1,3,5",
        ]
        starts = [NOW, datetime(2027, 2, 27, 23, 58), datetime(2028, 1, 31, 12, 0)]
        for expression in expressions:
            cron = parse(expression)
            for start in starts:
                fast = next_runs(cron, start, 4)
                slow = next_runs_by_scanning(cron, start, 4)
                self.assertEqual(fast, slow, f"{expression} from {start}")

    def test_every_returned_run_matches(self):
        for expression in ["*/15 9-17 * * 1-5", "0 9 1 * MON", "15 14 * JAN,JUN *"]:
            cron = parse(expression)
            for moment in next_runs(cron, NOW, 20):
                self.assertTrue(matches(cron, moment), f"{expression} -> {moment}")


class TestDescribe(unittest.TestCase):
    def test_sentences(self):
        cases = {
            "* * * * *": "Every minute.",
            "*/20 * * * *": "Every 20 minutes.",
            "0 0 * * *": "At 00:00.",
            "@daily": "At 00:00.",
            "30 3 * * 0": "At 03:30 on Sunday.",
            "0 12 1,15 * *": "At 12:00 on the 1st and 15th of the month.",
            "0 0 1 1 *": "At 00:00 on the 1st of the month in January.",
        }
        for expression, expected in cases.items():
            self.assertEqual(describe(parse(expression)), expected, expression)

    def test_weekday_range_reads_naturally(self):
        self.assertIn("Monday to Friday", describe(parse("0 9 * * 1-5")))

    def test_the_or_rule_is_spelled_out(self):
        text = describe(parse("0 9 1 * MON"))
        self.assertIn("either one", text)

    def test_every_expression_describes_without_crashing(self):
        for expression in ["* * * * *", "*/15 9-17 * * 1-5", "0 0 29 2 *",
                           "59 23 31 12 *", "*/2 0-3 * * 1,3,5", "0 */6 * * *",
                           "@weekly", "@yearly", "5 0 * JAN SUN"]:
            sentence = describe(parse(expression))
            self.assertTrue(sentence.endswith("."), expression)
            self.assertTrue(sentence[0].isupper(), expression)


if __name__ == "__main__":
    unittest.main()
