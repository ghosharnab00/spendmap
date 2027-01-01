"""Tests use SYNTHETIC emails and SMS (fake amounts, fake account ending 1111)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import email_parser  # noqa: E402
import server  # noqa: E402

FROM = "DBS Bank <dbsbank@dbs.com>"


def transfer_body(amt, bal, day="30-Dec-2026"):
    return (
        "Dear Customer,\n\n"
        "Thank you for choosing DBS Bank.\n\n"
        f"Your funds transfer request for INR {amt} from Account Number XXXXXXXX1111 "
        f"has been completed on {day} and the funds have been credited to the beneficiary account.\n\n"
        f"The available balance in your account is INR {bal}.\n\n"
        "If you have not done the above transaction, please contact us."
    )


PAY_BODY = (
    "Dear\n"
    "We have successfully transferred Rs. 1500.50 from your account ending with XXXXXXXX1111 "
    "to pay TESTCARD.\n"
    "Thank you for digibanking."
)


def sms_text(amt, bal):
    return (
        f"Dear Customer, Your account no XXXXXXXX1111 is debited with INR {amt} "
        f"on 30-Dec-2026. Current Balance is INR{bal}. to Test Shop thru UPI"
    )


class EmailParserTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        server.OFFSITE_DISABLED = True
        server.DATA_DIR = self.tmp.name
        server.STATE_PATH = os.path.join(self.tmp.name, "state.json")
        server.BACKUP_DIR = os.path.join(self.tmp.name, "backups")
        server.STATE = server.fresh_state()

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_funds_transfer_email(self):
        tx = email_parser.parse_email({
            "id": "m1",
            "from": FROM,
            "body": transfer_body("40.00", "1000.58"),
            "date": "2026-12-30T15:42:09Z",
        })
        self.assertIsNotNone(tx)
        self.assertEqual(tx["bank"], "DBS")
        self.assertEqual(tx["account"], "1111")
        self.assertEqual(tx["date"], "2026-12-30")
        self.assertEqual(tx["direction"], "debit")
        self.assertEqual(tx["amount"], 40.0)
        self.assertEqual(tx["balance"], 1000.58)
        self.assertEqual(tx["source"], "email")

    def test_reads_pay_email_with_ist_date(self):
        tx = email_parser.parse_email({
            "id": "m2",
            "from": FROM,
            "body": PAY_BODY,
            "date": "2026-12-30T20:00:00Z",
        })
        self.assertIsNotNone(tx)
        self.assertEqual(tx["amount"], 1500.5)
        self.assertEqual(tx["merchant"], "TESTCARD")
        self.assertIsNone(tx["balance"])
        self.assertEqual(tx["date"], "2026-12-31")  # 20:00 UTC is 01:30 IST next day

    def test_ignores_non_dbs_or_non_payment_emails(self):
        self.assertIsNone(email_parser.parse_email({
            "id": "x", "from": "Someone <a@example.com>", "body": transfer_body("40.00", "10.00"),
        }))
        self.assertIsNone(email_parser.parse_email({
            "id": "y", "from": FROM, "body": "Your statement is ready.",
        }))
        self.assertIsNone(email_parser.parse_email({
            "id": "z", "body": transfer_body("40.00", "10.00"),
        }))

    def test_email_matching_existing_sms_is_not_counted_twice(self):
        self.assertEqual(server.ingest_blob(sms_text("40.00", "1000.58"), "inbox")["added"], 1)
        res = server.ingest_emails([{
            "id": "m1",
            "from": FROM,
            "body": transfer_body("40.00", "1000.58"),
            "date": "2026-12-30T15:42:09Z",
        }])
        self.assertEqual((res["added"], res["matched_sms"]), (0, 1))
        self.assertEqual(len(server.STATE["transactions"]), 1)

    def test_late_sms_replaces_email_row(self):
        res_email = server.ingest_emails([{
            "id": "m3",
            "from": FROM,
            "body": transfer_body("75.00", "900.00"),
            "date": "2026-12-30T10:00:00Z",
        }])
        self.assertEqual(res_email["added"], 1)
        only = next(iter(server.STATE["transactions"].values()))
        self.assertEqual(only["source"], "email")

        res_sms = server.ingest_blob(sms_text("75.00", "900.00"), "inbox")
        self.assertEqual(res_sms["added"], 1)
        self.assertEqual(res_sms.get("replaced_email"), 1)
        self.assertEqual(len(server.STATE["transactions"]), 1)
        replaced = next(iter(server.STATE["transactions"].values()))
        self.assertNotEqual(replaced["source"], "email")

    def test_duplicate_email_ignored_and_distinct_payments_kept(self):
        e1 = {"id": "m4", "from": FROM, "body": transfer_body("20.00", "500.00"), "date": "2026-12-30T10:00:00Z"}
        self.assertEqual(server.ingest_emails([e1])["added"], 1)
        self.assertEqual(server.ingest_emails([e1])["duplicates"], 1)

        e2 = {"id": "m5", "from": FROM, "body": transfer_body("20.00", "480.00"), "date": "2026-12-30T11:00:00Z"}
        self.assertEqual(server.ingest_emails([e2])["added"], 1)
        self.assertEqual(len(server.STATE["transactions"]), 2)

    def test_different_accounts_do_not_match_as_twins(self):
        other_sms = (
            "Dear Customer, Your account no XXXXXXXX2222 is debited with INR 40.00 "
            "on 30-Dec-2026. Current Balance is INR1000.58. to Test Shop thru UPI"
        )
        server.ingest_blob(other_sms, "inbox")
        res = server.ingest_emails([{
            "id": "m6",
            "from": FROM,
            "body": transfer_body("40.00", "1000.58"),
            "date": "2026-12-30T15:42:09Z",
        }])
        self.assertEqual(res["added"], 1)
        self.assertEqual(len(server.STATE["transactions"]), 2)


if __name__ == "__main__":
    unittest.main()
