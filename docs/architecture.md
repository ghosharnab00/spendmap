# Architecture

Spend Map is deliberately small: one Python file for the server, one for parsing, one for the bank registry, one for the question engine, and a static web page. There are no dependencies beyond the Python 3 that ships with macOS.

```
 iPhone                                   iCloud Drive                         Mac
+------------------+   Shortcut      +---------------------+   watcher   +---------------------------+
| Messages (SMS)   | --------------> | SpendMap/           | ----------> | server.py                 |
| bank alerts      |  filter + write | bank-sms.txt        |  every 3 s  |  - sms_parser.py (parse)  |
+------------------+                 +---------------------+             |  - categorise + pair      |
                                                                          |  - data/state.json        |
 paste box / API  ----------------------------------------------------> |  - ask.py (questions)     |
                                                                          +-------------+-------------+
                                                                                        | 127.0.0.1:8765
                                                                                        v
                                                                          +---------------------------+
                                                                          | static/ web dashboard     |
                                                                          | accounts, months, ask     |
                                                                          +---------------------------+
```

## Why the iPhone is in the loop

Banks in India do not offer a personal API. The Account Aggregator system needs a licensed data user. And macOS stops other programs reading the Messages database without Full Disk Access, which in testing was attributed to the Python program rather than the launcher app. So the phone reads its own messages (Shortcuts is allowed to) and hands the Mac a plain text file through iCloud Drive.

## Components

| File | Role |
|---|---|
| `server.py` | HTTP server on 127.0.0.1, state storage, file watcher, categorisation rules, self-transfer pairing, backups, optional login |
| `banks.py` | Registry of supported banks: sender ids, name patterns, made-up sample messages. Adding a bank is one entry. Tests check every sample |
| `sms_parser.py` | Turns an SMS into a transaction: amount, direction, balance, account ending, date, merchant. Drops OTP and promotional texts. Unreadable bank texts go to a review queue |
| `email_parser.py` | Optional second source for bank alert emails (currently DBS outgoing transfers). Deduplicates against SMS copies and lets a late SMS replace an email row |
| `ask.py` | Answers questions. Offline rule-based engine by default. Optional Claude mode that sends a summary to the Anthropic API |
| `static/` | Single-page dashboard (plain JavaScript, no build step) |
| `clean_inbox.py` | Strips non-bank blocks from the inbox file if it ever needs it |
| `install.sh`, `run.sh`, `make-app.sh`, `install-autostart.sh` | Install and run helpers for macOS |
| `tests/` | Parser tests using synthetic messages, and a generator for demo data |

## Data flow

1. The Shortcut writes one block per bank message:
   ```
   #SMS#
   Date: <date sent>
   Sender: <conversation name, e.g. a bank sender id>
   <message text>
   ```
2. The watcher notices the file changed (modified time or size) and re-reads it.
3. `sms_parser.parse_blob` splits it into blocks and parses each one:
   - `tx`: a transaction, stored by id = SHA-1 of the lower-cased text. The same text is never stored twice, so ingest is incremental and idempotent.
   - `review`: looks like a bank transaction but could not be read. Shown in the Review tab.
   - `skip`: not a bank transaction. Never stored.
4. The bank is taken from the sender id, or from the wording of the message when the sender is empty (the registry in `banks.py`). Upcoming-payment reminders ("will be debited", "due by") are ignored because no money has moved yet.
5. At read time the server resolves each transaction to a category: your manual choice, else your rules, else the built-in rules. Debits and credits of the same amount on different banks within a day are paired as self transfers and excluded.
6. The dashboard polls `/api/version` every 2.5 seconds and reloads when it changes.

## Data model (`data/state.json`)

```
{
  "version": 12,                       // bumped on every change
  "transactions": { "<id>": {
      "bank": "DBS", "account": "1234", "date": "2026-12-30",
      "direction": "debit", "amount": 40.0, "balance": 1000.58,
      "merchant": "Example Cafe", "cat": "Food & Dining"?, "raw": "<sms text>" } },
  "review": { ... },                   // unreadable bank texts
  "settings": { "categories": [...], "rules": [...], "inbox_path": "...", "ai_mode": "offline" },
  "meta": { "inbox_mtime": ..., "inbox_size": ... }
}
```

A transaction's `cat` is only set when you change it by hand. Everything else is recomputed, so improving a rule or the parser improves old data too (`POST /api/reparse` re-reads stored messages).

## Storage and backups

- `data/state.json` is written atomically (temp file then rename).
- Hourly copies (last 48) go to `data/backups/hourly/`, a daily copy to `data/backups/` (last 14 kept) and a monthly copy to `data/backups/monthly/` (kept forever).
- `GET /api/export.json` downloads everything. `python3 server.py --restore FILE` merges a backup into a fresh install.
- Set `SPENDMAP_EXTRA_BACKUP=/some/folder` to also copy the daily backup to a second place.

## Security model

- Binds to `127.0.0.1` only. Requests with another Host header are rejected, and every change (POST) must carry a custom header, so a web page you visit cannot silently drive the API.
- Optional login (`--set-password`): HTTP Basic, PBKDF2-SHA256 (300,000 rounds) with a per-install salt in `data/auth.json` (mode 600).
- The only outbound network call is Claude mode in the Ask tab, off by default, and it needs your own key in the environment. It sends monthly and category totals and balances. It sends payee names only if you tick the extra box.
- Raw SMS are kept in `data/state.json` (field `raw`). Treat the data folder like your bank statements.

## Extending

- New bank or SMS wording: add a synthetic example to `tests/test_sms_parser.py`, then adjust `sms_parser.py`.
- Email alert backup (for small payments when SMS is skipped): see [docs/email-backup.md](email-backup.md).
- New categories or rules: the Rules tab, or `DEFAULT_RULES` in `server.py`.
- New questions: add a branch to `ask.answer_offline`, or use Claude mode.
