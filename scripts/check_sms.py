#!/usr/bin/env python3
"""Check how Spend Map reads ONE bank SMS, entirely on your computer.

  python3 scripts/check_sms.py "Rs.500.00 debited from A/c XX1234 on 30-12-26 ..." [--sender VM-HDFCBK-S]

Replace real digits and names with made-up ones first if you plan to share the result.
It prints what was understood and a ready-to-paste sample for banks.py.
"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sms_parser

ap = argparse.ArgumentParser()
ap.add_argument("text")
ap.add_argument("--sender", default=None, help="SMS header, for example VM-HDFCBK-S")
a = ap.parse_args()
kind, p = sms_parser.parse_sms(a.text, a.sender)
print(f"result   : {kind}")
if p:
    for k in ("bank", "direction", "amount", "balance", "account", "date", "merchant"):
        print(f"{k:9}: {p.get(k)}")
    print("\nIf this is right, add it to the bank's `samples` in banks.py (use made-up numbers and names):\n")
    print(f'  ({a.text!r}, "{p["direction"]}", {p["amount"]}),')
else:
    print("The message was not recognised as a bank transaction. Please open a bank request with a redacted copy.")
