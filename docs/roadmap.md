# Roadmap

Spend Map is for **iPhone and Mac**. iOS does not let apps read SMS, so the iPhone side stays a Shortcut and the Mac side stays a local server. That design is the point, so the roadmap builds on it instead of replacing it.

## Next
- Dashboard: left sidebar of accounts with balances, budget bars from your own monthly limits, balance-over-time line per account.
- Mark categories as one-off (wedding, trip) so they can be left out of "average per month".
- Per-bank parser modules, each with its own samples (the registry in `banks.py` is the first step).
- Import bank e-statements (PDF or CSV) to fill months the phone no longer holds and autopays that send no SMS.

## Later
- SQLite storage for very large histories (the JSON store is fine for several thousand transactions).
- A ready-made, shareable Shortcut file and a one-tap install link.
- Credit card statements as a second feed.
- Optional encrypted backup to a folder you choose.

## Not planned
- Cloud sync, accounts or analytics. Your bank data stays on your devices.
