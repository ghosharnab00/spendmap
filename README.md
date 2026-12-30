# Spend Map

A private, local spending dashboard for your bank accounts, built from the bank SMS you already receive. It runs only on your Mac. It never logs in to a bank, uses no bank API, and sends nothing to the internet.

It was built for Indian bank SMS (INR, UPI, NEFT, card bills) and tested with DBS and PNB message layouts. Other banks usually work after a small parser tweak (see "Teaching it a new SMS layout").

## What you get

- How many bank accounts you have, with the latest balance read from each account's SMS.
- Click an account (or "All accounts") to see it month by month: an income line and spending bars.
- Click a month to see the expenditure breakdown by category, the income breakdown, and where income came from.
- Transactions with search, filters and one-click recategorising. It remembers your choice for that merchant.
- A Review queue for bank messages it could not read, so nothing is silently lost.
- Your data is stored on disk, backed up automatically, and updated incrementally. Repeats are ignored.

## How it works

```
iPhone Messages  ->  iPhone Shortcut  ->  a text file in iCloud Drive  ->  Spend Map on your Mac  ->  dashboard
 (bank SMS)         (filters bank SMS)     (SpendMap/bank-sms.txt)          (parses, stores, shows)
```

macOS blocks other apps from reading your Messages database, so the iPhone does the reading and hands the Mac a plain text file through iCloud Drive. The Shortcut only writes messages that contain "debited", "credited" or "transferred". OTPs and promotional texts are never written.

## Quick start (Mac)

Requirements: macOS with Python 3 (`/usr/bin/python3` is fine), an iPhone, and iCloud Drive on for both devices with the same Apple ID.

```bash
git clone <this repository>
cd spendmap-public
./run.sh            # starts the server and opens http://127.0.0.1:8765
```

Optional:

```bash
./make-app.sh             # builds a double-clickable "Spend Map.app" in the parent folder
./install-autostart.sh    # keep it running from login (remove with --remove)
python3 server.py --set-password   # turn on a login (user name: spendmap)
python3 -I tests/test_sms_parser.py  # run the tests
```

Try it without a phone: open the **Setup** tab and paste a few SMS into the box.

## Connect your iPhone

Follow [docs/iphone-shortcut.md](docs/iphone-shortcut.md). It takes about 15 minutes once.

## Where your data lives, and backups

Everything is in the `data/` folder next to `server.py` (ignored by git):

| File | What it is |
|---|---|
| `data/state.json` | all transactions, your rules and categories |
| `data/backups/state-YYYYMMDD.json` | a daily copy, the last 14 are kept |
| `data/backups/monthly/state-YYYYMM.json` | one copy per month, kept forever |

Updates are incremental: each SMS is identified by a hash of its text, so running the Shortcut again never creates duplicates.

- Full backup file: open `http://127.0.0.1:8765/api/export.json`.
- Spreadsheet export: Setup tab, "Export all as CSV".
- Restore into a fresh install: `python3 server.py --restore path/to/backup.json` (adds missing transactions and your rules).
- A second copy somewhere else (for example an external drive): start the server with `SPENDMAP_EXTRA_BACKUP=/path/to/folder`.
- Use a different data folder with `python3 server.py --data /path/to/folder`.

Moving to another Mac or Apple ID: copy the `data/` folder across. Nothing depends on an account.

## Privacy and security

- The server listens on `127.0.0.1` only and rejects requests with a foreign Host header or without its custom header (basic protection against other web pages talking to it).
- Optional login: `python3 server.py --set-password` stores a salted PBKDF2 hash in `data/auth.json` and the browser then asks for a user name (`spendmap`) and the password. Turn it off with `--remove-password`.
- Bank messages are parsed locally. OTP, promotional and non-bank texts are dropped before anything is stored.
- The iCloud file contains the bank SMS the Shortcut copied. iCloud Drive is Apple's service and is covered by your Apple account's security. If you do not want even that, use the paste box instead.
- Do not commit `data/` or screenshots of your dashboard to a public place.

## Categories and rules

Built-in rules cover food, groceries, transport, shopping, subscriptions, bills, insurance, health, travel, entertainment, cards, cash, EMIs, investments, salary and interest. Change a transaction's category and tick "Remember" to create your own rule. Your rules always win over built-in ones. Manage them in the **Rules** tab.

Self transfers between your own accounts (same amount, opposite direction, one day apart, different banks) are paired and excluded from income and spending.

## Teaching it a new SMS layout

1. Add a made-up example of the message (fake amount, fake name) to `tests/test_sms_parser.py`.
2. Run `python3 -I tests/test_sms_parser.py` and adjust `sms_parser.py` until it passes.
3. If a message never names its bank and the Shortcut cannot supply a sender, add a hint to `LAYOUT_HINTS`.
4. Use the dashboard's `/api/reparse` (POST) to re-read already stored messages with the new parser.

Never commit real messages. Keep test data synthetic.

## Known limits

- It reads only what the banks text you. Banks do not text every transaction, so totals can be incomplete.
- Credit card swipes appear only if the card issuer's SMS are included. The bank's card bill payment shows as "Card Bill".
- Many UPI debits have no merchant in the SMS, so they show as "Unknown" until you categorise them.
- The iPhone Shortcut route needs iCloud sync, which can lag by a few minutes.
- Reading the Mac's own Messages app directly (an optional switch in the Setup tab) needs Full Disk Access and did not work reliably in testing, because macOS attributed the access to the Python program rather than the launcher app. Use the iPhone route.

## License

MIT, see [LICENSE](LICENSE). This is personal-finance software provided as is, with no warranty. It is not financial advice.
