#!/usr/bin/env python3
"""Regenerates docs/banks.md from banks.py. Run: python3 scripts/gen_banks_doc.py"""
import os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import banks

lines = ["# Supported banks", "",
         f"{len(banks.BANKS)} banks. **Verified** means the layouts were checked against real messages. "
         "**Template** means the wording comes from publicly documented SMS formats and has not been verified. "
         "If a template is wrong for you, please [open a bank issue](../../../issues/new?template=bank-request.md) "
         "with a redacted example (digits blanked, names replaced).", "",
         "| Bank | Status | SMS sender ids | Sample layouts |", "|---|---|---|---|"]
for b in banks.BANKS:
    lines.append(f"| {b['name']} | {'Verified' if b['verified'] else 'Template'} | {', '.join(b['senders'])} | {len(b['samples'])} |")
lines += ["", "Sender ids are the short names that appear as the SMS header, for example `VM-HDFCBK-S`. They vary by region and over time, "
          "which is why Spend Map also recognises the bank from the wording of the message.", "",
          "Add your bank: edit `banks.py`, add one entry with two made-up sample messages, and run `python3 -I tests/test_sms_parser.py`. "
          "See [CONTRIBUTING.md](../CONTRIBUTING.md).", ""]
open(os.path.join(ROOT, "docs", "banks.md"), "w").write("\n".join(lines))
print("wrote docs/banks.md")
