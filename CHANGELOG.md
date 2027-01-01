# Changelog

## Unreleased
- Optional email backup (`email_parser.py`, `POST /api/ingest-email`) with SMS-first deduplication (a late SMS replaces an email row) and docs on the 1 Jan 2027 RBI change (SMS no longer required for payments of Rs 500 or less). Currently recognises DBS outgoing transfer alert emails.
- Backups: a second copy outside the data folder (iCloud Drive by default), automatic recovery when the main file is damaged or missing, a backup card in Setup, and tests for all of it.
- Phone access through Tailscale: the server accepts your own Tailscale name, and refuses remote visits until a dashboard password is set.
- Docs: live automations (run the Shortcut when a text containing debited or credited arrives), with the exact steps for current iOS.
- The inbox file is tidied automatically: the Shortcut re-adds recent messages on every run, so exact duplicates are dropped once it passes 512 KB.
- Fix: the live demo shipped without its data file and its nav bar covered the page on narrow screens.
- Fix: the budget card says "Left to spend" when a budget is set.

## 0.2.0 (2026-12-31)
- **New dashboard.** Home shows the answer first: how much you have spent this month against last month's pace (or against a budget you set), with category rings, insight cards, a "To review" queue with one-tap categories, and a day-by-day activity list. Sidebar on desktop, tab bar on phones, light and dark themes.
- **32 Indian banks** in a registry (`banks.py`). Adding a bank is one entry plus two made-up sample messages. DBS and PNB are verified; the rest are templates.
- **Ask tab:** offline question engine, with an optional Claude mode (own key, off by default).
- Upcoming-payment reminders ("will be debited", "due by") are no longer counted as transactions.
- Rules can have conditions: amount range, direction, date range, day of month, round amounts.
- Backups: hourly, daily and monthly, plus JSON export and `--restore`.
- Optional login (`--set-password`).
- `scripts/check_sms.py` to test a single message locally; issue templates to request or verify a bank.
- One-command installer (`./install.sh --app`), Homebrew tap.

## 0.1.0 (2026-12-30)
- First public release: iPhone Shortcut feed, local Mac server, DBS and PNB parsing, basic dashboard.
