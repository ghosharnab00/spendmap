---
name: Verify my bank
about: "Confirm that a bank's messages are read correctly, so it can be marked verified"
title: "Verify: <bank name>"
labels: verification
---

**Bank:**

**I ran** `python3 scripts/check_sms.py "<my message>"` **on a real message from my account and the result was:**
- [ ] bank, direction (debit or credit) and amount were all correct
- [ ] account ending was correct
- [ ] balance was correct (or the message has none)
- [ ] payee/merchant was correct (or the message has none)

**How many different message types did you try?** (UPI debit, UPI credit, card spend, NEFT, ATM, autopay...)

**Anything wrong?** (paste a REDACTED example: digits as 9s, names as XXXX)

Do not paste real account numbers, balances or names.
