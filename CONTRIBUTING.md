# Contributing

Thank you for helping. The most useful contribution is **adding or correcting a bank**.

## Add or fix a bank (about 10 minutes)

1. Open `banks.py` and add (or edit) an entry: sender ids, a name pattern, and two made-up sample messages in that bank's wording.
2. Run `python3 -I tests/test_sms_parser.py`. Every sample is parsed automatically and must produce the right bank, direction and amount.
3. If the parser cannot read your wording, adjust `sms_parser.py` and keep the tests green.
4. Run `python3 scripts/gen_banks_doc.py` to refresh `docs/banks.md`.
5. Open a pull request.

## Rules for examples

- **Never commit real messages, names, balances or account numbers.** Use fake amounts, fake names and made-up account endings.
- Mark your entry `verified: True` only if you checked the layout against real messages from your own account.

## Other ways to help

- Bug reports with a redacted example SMS.
- Documentation, screenshots made with demo data (`python3 tests/make_demo_sms.py`).
- UI ideas. The dashboard is plain JavaScript with no build step, so it is easy to change.

## Principles

- Local first. No cloud, no accounts, no analytics.
- No dependencies beyond the Python that ships with macOS.
- Boring and readable beats clever.
