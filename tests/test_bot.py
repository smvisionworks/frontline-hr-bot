"""Run:  .venv\\Scripts\\python -m unittest discover -s tests -v"""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.classifier import Classifier, apply_rules  # noqa: E402
from bot.engine import Bot  # noqa: E402

THANDIWE, JOHAN = "0710000001", "0710000004"


class RuleTests(unittest.TestCase):
    def test_family_member_sick_becomes_leave(self):
        self.assertEqual(apply_rules("my son is sick", "sick_report", 0.9),
                         ("leave_request", False, "family responsibility"))

    def test_own_sickness_stays_sick_report(self):
        self.assertEqual(apply_rules("im sick today", "sick_report", 0.9),
                         ("sick_report", False, None))

    def test_harassment_always_goes_to_hr(self):
        intent, handover, reason = apply_rules("my supervisor is shouting at me", "other", 0.99)
        self.assertTrue(handover)
        self.assertEqual(reason, "harassment or abuse")

    def test_injury_beats_family_rule(self):
        _, handover, reason = apply_rules("i got injured on duty", "sick_report", 0.9)
        self.assertTrue(handover)
        self.assertEqual(reason, "injury on duty")

    def test_low_confidence_goes_to_hr(self):
        self.assertEqual(apply_rules("hmm", "other", 0.2), ("other", True, "low confidence"))


class BotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = Classifier()

    def setUp(self):
        self.bot = Bot(classifier=self.classifier, today=date(2026, 12, 21))  # a Monday

    def test_leave_balance_uses_worker_data(self):
        out = self.bot.handle(THANDIWE, "how many leave days do i have left")
        self.assertEqual(out["debug"]["intent"], "leave_balance")
        self.assertIn("9 annual leave days", out["reply"])
        self.assertEqual(self.bot.inbox, [])

    def test_isizulu_message_gets_isizulu_reply(self):
        out = self.bot.handle(THANDIWE, "ngiyagula namuhla")
        self.assertEqual(out["debug"]["intent"], "sick_report")
        self.assertIn("Sengathi", out["reply"])

    def test_pay_query_answers_and_tells_payroll(self):
        out = self.bot.handle(THANDIWE, "my pay is short this month why")
        self.assertIn("R5 305.20", out["reply"])  # 5480 - 54.80 - 120
        self.assertEqual(self.bot.inbox[-1]["kind"], "payroll check")

    def test_payday_question_does_not_bother_payroll(self):
        out = self.bot.handle(THANDIWE, "when is payday")
        self.assertIn("2026-12-23", out["reply"])
        self.assertEqual(self.bot.inbox, [])

    def test_no_annual_leave_left(self):
        self.bot.handle(JOHAN, "i want to take leave on 20 december")
        self.assertEqual(self.bot.inbox[-1]["detail"], "no annual leave left")

    def test_shift_list_and_change_request(self):
        out = self.bot.handle(THANDIWE, "can i swap my sunday shift with thabo")
        self.assertIn("Mon 21/12: 06:00-14:00", out["reply"])
        self.assertIn("Sun 27/12: off", out["reply"])
        self.assertEqual(self.bot.inbox[-1]["kind"], "shift change")

    def test_family_sick_logged_as_family_leave(self):
        out = self.bot.handle(THANDIWE, "my son is sick i must take him to doctor")
        self.assertEqual(out["debug"]["intent"], "leave_request")
        self.assertEqual(self.bot.inbox[-1]["kind"], "family responsibility leave")

    def test_unknown_number_goes_to_hr(self):
        self.bot.handle("0719999999", "hello")
        self.assertEqual(self.bot.inbox[-1]["detail"], "unknown number")

    def test_harassment_marked_urgent(self):
        self.bot.handle(THANDIWE, "my supervisor is shouting at me")
        self.assertEqual(self.bot.inbox[-1]["kind"], "urgent")


if __name__ == "__main__":
    unittest.main()
