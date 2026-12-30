#!/usr/bin/env python3
"""Rewrite the iCloud inbox file keeping only unique bank transaction messages
(everything Spend Map did not recognise as a bank message is dropped, e.g. OTPs).
Run it any time; the dashboard data is not affected."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sms_parser as sp
F = os.path.expanduser("~/Library/Mobile Documents/com~apple~CloudDocs/SpendMap/bank-sms.txt")
blocks = sp.split_blocks(open(F, encoding="utf8").read())
keep, seen = [], set()
for sender, rec, text in blocks:
    k, _ = sp.parse_sms(text, sender, rec)
    if k in ("tx", "review") and text not in seen:
        seen.add(text)
        keep.append(f"#SMS#\nDate: {rec or ''}\nSender: {sender or ''}\n{text}\n")
open(F, "w", encoding="utf8").write("".join(keep))
print(f"blocks {len(blocks)} -> kept {len(keep)} unique bank messages")
