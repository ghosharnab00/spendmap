"""Tests use SYNTHETIC SMS (fake amounts/names) in typical Indian bank formats.
Formats are assumptions until checked against real messages."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sms_parser import parse_sms, parse_blob  # noqa: E402
import banks  # noqa: E402

CASES = [
    # (sender, text, bank, direction, amount, balance, merchant_contains, date)
    ("VM-PNBSMS",
     "A/c XX1234 debited by Rs.500.00 on 29-12-2026 trf to RAHUL SHARMA Refno 123456789012. Avl Bal Rs.12,345.67. If not you, call 1800-180-2222 -PNB",
     "PNB", "debit", 500.0, 12345.67, "RAHUL", "2026-12-29"),
    ("AX-DBSBNK",
     "Your a/c XX5678 is debited by INR 1,250.00 on 29-Dec-26. Info: UPI/DR/123456789012/SWIGGY/okicici/Payment. Avl Bal: INR 45,000.10",
     "DBS", "debit", 1250.0, 45000.10, "SWIGGY", "2026-12-29"),
    ("AX-DBSBNK",
     "INR 117,000.00 credited to your DBS a/c XX5678 on 01Jan27 by NEFT from ACME PAYROLL. Available balance INR 160,000.00",
     "DBS", "credit", 117000.0, 160000.0, "ACME", "2027-01-01"),
    ("VM-PNBSMS",
     "Dear Customer, A/c XXXXXX4321 credited with Rs.2,000.00 on 30/12/26 from vpa friend@okaxis UPI Ref 987654321098. Bal Rs.8,000.00 -PNB",
     "PNB", "credit", 2000.0, 8000.0, "friend", "2026-12-30"),
    ("AX-DBSBNK",
     "Rs.5,000.00 debited from your DBS account XX5678 on 2026-12-28 for SIP via ACH D- EXAMPLE MUTUAL FUND. Avl Bal INR 40,000.00",
     "DBS", "debit", 5000.0, 40000.0, None, "2026-12-28"),
]

SKIPS = [
    ("VM-PNBSMS", "123456 is your OTP for login. Do not share with anyone. -PNB"),
    ("AX-DBSBNK", "Pre-approved loan offer for you! Apply now at dbs.com"),
    ("JD-AMAZON", "Your order has shipped. Rs.500 charged."),  # not a bank
    ("VM-PNBSMS", "Your credit card statement for Dec is generated. Minimum amount due Rs.200 is due on 05-Jan."),
]


REAL_LAYOUTS = """#SMS#
Date: 30 December 2026 at 9:12 PM
Sender: DBSBNK-S
Dear Customer, Your account no XXXXXXXX1111 is debited with INR 40.00 on 30-Dec-2026. Current Balance is INR1000.58.
#SMS#
Date: 30 December 2026 at 6:16 PM
Sender: PNBSMS-S
A/c X2222 debited INR 70.00 Dt 30-12-26 18:16:42 to Test Person thru UPI:111222333444.Bal INR 2000.89 Not u?Fwd this SMS to 9000000000
"""


class BankRegistryTests(unittest.TestCase):
    """Every bank in banks.py carries synthetic samples. They must all parse."""

    def test_every_sample_parses_with_bank_detected_from_wording(self):
        for b in banks.BANKS:
            for text, direction, amount in b["samples"]:
                kind, p = parse_sms(text, None)
                self.assertEqual(kind, "tx", f'{b["id"]}: {text}')
                self.assertEqual(p["bank"], b["id"], f'{b["id"]} detected as {p["bank"]}: {text}')
                self.assertEqual(p["direction"], direction, f'{b["id"]}: {text}')
                self.assertAlmostEqual(p["amount"], amount, msg=f'{b["id"]}: {text}')

    def test_bank_detected_from_sender_header(self):
        neutral = "Rs.500.00 debited from A/c XX1234 on 30-12-26 (UPI Ref 123456789012)."
        for b in banks.BANKS:
            kind, p = parse_sms(neutral, f'VM-{b["senders"][0]}-S')
            self.assertEqual((kind, p["bank"]), ("tx", b["id"]), b["id"])

    def test_upcoming_payment_notices_are_not_transactions(self):
        kind, _ = parse_sms("Payment of INR 99.99 towards Merchant Example to be debited from ICICI Bank Credit Card 1234, as per Standing Instruction ABC, is due by 05/01/2027.", "ICICIT-T")
        self.assertEqual(kind, "skip")

    def test_registry_is_well_formed(self):
        ids = [b["id"] for b in banks.BANKS]
        self.assertEqual(len(ids), len(set(ids)))
        for b in banks.BANKS:
            self.assertTrue(b["samples"], b["id"])


class ParserTests(unittest.TestCase):
    def test_shortcut_layouts(self):
        txs, reviews, skipped = parse_blob(REAL_LAYOUTS)
        self.assertEqual([t["bank"] for t in txs], ["DBS", "PNB"])
        self.assertEqual([t["amount"] for t in txs], [40.0, 70.0])
        self.assertEqual([t["balance"] for t in txs], [1000.58, 2000.89])
        self.assertEqual(txs[1]["merchant"], "Test Person")
        self.assertEqual(txs[0]["date"], "2026-12-30")

    def test_bank_from_layout_and_card_bill(self):
        blob = """#SMS#
Date: 30 December 2026 at 9:12 PM
Sender:
Dear Customer, Your account no XXXXXXXX1111 is debited with INR 40.00 on 30-Dec-2026. Current Balance is INR1000.58.
#SMS#
Date: 30 December 2026 at 8:00 PM
Sender:
We have transferred Rs. 1500.00 from your account ending with XXXXXXXX1111 to pay ICICICARD bill. Team DBS
#SMS#
Date: 30 December 2026 at 7:00 PM
Sender:
Hi! Your Dec 2026 salary transfer of Rs 1,00,000 from Acme Pvt Ltd has been initiated. - ExamplePay Payroll
"""
        txs, reviews, skipped = parse_blob(blob)
        self.assertEqual([t["bank"] for t in txs], ["DBS", "DBS"])
        self.assertEqual(txs[1]["direction"], "debit")
        self.assertEqual(txs[1]["amount"], 1500.0)
        self.assertEqual(txs[1]["merchant"], "ICICICARD")
        self.assertEqual(skipped, 1)

    def test_parses(self):
        for sender, text, bank, direction, amount, bal, merch, date in CASES:
            kind, p = parse_sms(text, sender)
            self.assertEqual(kind, "tx", text)
            self.assertEqual(p["bank"], bank, text)
            self.assertEqual(p["direction"], direction, text)
            self.assertAlmostEqual(p["amount"], amount, msg=text)
            self.assertEqual(p["balance"], bal, text)
            self.assertEqual(p["date"], date, text)
            if merch:
                self.assertIn(merch.lower(), p["merchant"].lower(), text)

    def test_skips(self):
        for sender, text in SKIPS:
            kind, _ = parse_sms(text, sender)
            self.assertEqual(kind, "skip", text)

    def test_review_when_unreadable(self):
        kind, p = parse_sms("Your PNB a/c XX1234 was debited. Please check passbook.", "VM-PNBSMS")
        self.assertEqual(kind, "review")

    def test_blob_marker_format(self):
        blob = "#SMS#\nSender: AX-DBSBNK\nDate: 2026-12-29T10:15:00+05:30\n" + CASES[1][1] + "\n#SMS#\nSender: X\n123 OTP"
        txs, reviews, skipped = parse_blob(blob)
        self.assertEqual(len(txs), 1)
        self.assertEqual(skipped, 1)
        self.assertEqual(txs[0]["received"], "2026-12-29T10:15:00+05:30")

    def test_same_text_same_id(self):
        _, a = parse_sms(CASES[0][1], "VM-PNBSMS")
        _, b = parse_sms(CASES[0][1], "VM-PNBSMS")
        self.assertEqual(a["id"], b["id"])


if __name__ == "__main__":
    unittest.main()
