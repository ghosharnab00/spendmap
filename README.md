<p align="center"><img src="docs/images/logo.svg" width="88" alt="Spend Map logo"></p>

# Spend Map

[![tests](https://github.com/ghosharnab00/spendmap/actions/workflows/tests.yml/badge.svg)](https://github.com/ghosharnab00/spendmap/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Platform](https://img.shields.io/badge/iPhone%20%2B%20Mac-local%20only-blue)

**A private spending dashboard for Indian bank accounts, built from the bank SMS you already get. iPhone and Mac. No bank login, no cloud, no account.**

iOS does not let apps read your SMS, so most Indian expense trackers either work only on Android or ask for your bank credentials. Spend Map takes a different route: a short iPhone Shortcut copies only your bank debit and credit alerts to a file in your own iCloud Drive, and a small app on your Mac turns them into a dashboard. Nothing is uploaded anywhere.

**[Try the live demo](https://ghosharnab00.github.io/spendmap/demo/)** (made-up data, runs in your browser, nothing is sent anywhere)

![Spend Map demo](docs/images/demo.gif)

- **32 Indian banks** recognised from the SMS sender or wording ([list](docs/banks.md)), including UPI, NEFT, card and autopay messages. DBS and PNB are verified against real messages, the rest are templates the community can confirm.
- **Accounts, months, breakdowns:** balance per account, income line and spending bars, category and payee breakdowns, this month vs last month.
- **Ask your money questions** ("how much did I spend on food in November?"), offline by default.
- **Yours to keep:** plain files on your Mac, automatic backups, one-command install, MIT licensed.

## How it works in three steps

1. **Your iPhone** copies only your bank debit and credit alerts, as they arrive, into a file in your own iCloud Drive (a short Shortcut you set up once).
2. **Your Mac** reads that file, understands each message, and keeps everything in plain files you own.
3. **You** open a local dashboard: balances, income and spending by month, breakdowns, and an Ask box.

If this is useful, a star helps other people find it.

## What you get

![Dashboard](docs/images/dashboard.png)

- How many bank accounts you have, with the latest balance read from each account's SMS.
- Click an account (or "All accounts") to see it month by month: an income line and spending bars.
- Click a month to see the expenditure breakdown by category, the income breakdown, and where income came from.
- Transactions with search, filters and one-click recategorising. It remembers your choice for that merchant.
- **Ask**: type a question like "How much did I spend on food last month?" and get an answer. It works offline by default. An optional Claude mode handles open-ended questions (see below).
- A Review queue for bank messages it could not read, so nothing is silently lost.
- Your data is stored on disk, backed up automatically, and updated incrementally. Repeats are ignored.

![Transactions](docs/images/transactions.png)

All screenshots use made-up demo data.

## How it works

```
iPhone Messages  ->  iPhone Shortcut  ->  a text file in iCloud Drive  ->  Spend Map on your Mac  ->  dashboard
 (bank SMS)         (filters bank SMS)     (SpendMap/bank-sms.txt)          (parses, stores, shows)
```

macOS blocks other apps from reading your Messages database, so the iPhone does the reading and hands the Mac a plain text file through iCloud Drive. The Shortcut only writes messages that contain "debited", "credited" or "transferred". OTPs and promotional texts are never written.

## Install (macOS, about two minutes)

With Homebrew:

```bash
brew tap ghosharnab00/spendmap
brew install spendmap
spendmap                 # then open http://127.0.0.1:8765
```

Or from source:

```bash
git clone https://github.com/ghosharnab00/spendmap.git
cd spendmap
./install.sh --app    # checks Python, runs the tests, creates your private data folder,
                      # prepares the iCloud inbox, builds "Spend Map.app", starts the dashboard
```

Useful flags: `--autostart` (keep it running from login), `--no-open` (do not open the browser). The installer is safe to run again.

The only requirement is the Python 3 that comes with macOS (`/usr/bin/python3`, installed with the Xcode command line tools). There is nothing to `pip install`.

Spend Map is built for iPhone and Mac. (`python3 server.py` also runs elsewhere, and you can paste SMS into the Setup tab, but the automatic feed needs an iPhone with iCloud Drive.)

Then connect your iPhone: **[add the ready-made Shortcut](https://www.icloud.com/shortcuts/b4bf6def602747d98cd6c00ad7d6abf1)** and follow [docs/iphone-shortcut.md](docs/iphone-shortcut.md) (about 5 minutes, once).

Try it first without a phone: open the **Setup** tab and paste a few SMS, or run `python3 tests/make_demo_sms.py` to generate fake messages to paste.

## On your iPhone, away from home

The dashboard runs on your Mac, so your phone reaches it through [Tailscale](https://tailscale.com) (free for personal use). Nothing goes through a public server.

1. Install Tailscale on the Mac and on the iPhone and sign in with the same account.
2. Set a dashboard password: `python3 server.py --set-password`, then restart Spend Map. **Spend Map refuses remote visits until a password exists.**
3. In Terminal, run `tailscale serve --bg 8765` (if the command is not found, use `/Applications/Tailscale.app/Contents/MacOS/Tailscale serve --bg 8765`). Tailscale may ask you to turn on HTTPS for your network; follow the link it prints.
4. On the iPhone, open the `https://<your-mac>.<your-network>.ts.net` address that step 3 prints, log in as `spendmap`, then Share, **Add to Home Screen**.

The Mac must be awake and online. Spend Map only accepts your own Tailscale name and `localhost`, and nothing else.

## Your data stays safe

Your transactions live in one file on your Mac. Spend Map protects it in layers:

- Hourly, daily and monthly snapshots next to it.
- A **second copy outside that folder**, written on every change. On a Mac with iCloud Drive it goes to `iCloud Drive/SpendMap/backups` by default (30 daily copies, one per month forever). You can point it at an external drive in Setup.
- If the main file is damaged or deleted, the next start restores the newest good copy by itself. The damaged file is kept, never thrown away.
- A save that suddenly holds far fewer transactions never overwrites the good copy.

Nothing leaves your own devices. Time Machine on top of this is still a good idea.

## Sync from your Mac too

If the Shortcut has synced to your Mac through iCloud, Spend Map can run it there: press **Sync now**, or turn on "Sync automatically when I open Spend Map" in Setup. Your Mac needs to receive your texts (iPhone: Settings, Messages, Text Message Forwarding).

## Ask: questions about your money

![Ask](docs/images/ask.png)

- **Offline mode (default).** A built-in engine answers things like "how much did I spend in November", "top 5 merchants in October", "what is my income each month", "what are my balances", "how much did I save in December". Nothing leaves your computer.
- **Claude mode (optional, opt-in).** For open-ended questions, Spend Map can send a *summary* of your data (monthly totals, category totals, balances) and your question to the Anthropic API. You must provide your own key: `export ANTHROPIC_API_KEY=...` in the shell that starts the server. The key is never written to a file. Payee names are sent only if you tick a second box. Turn it on in the Ask tab. It is off until you do.

## Supported banks and contributing

**Is your bank's message read correctly?** Test one message on your own computer: `python3 scripts/check_sms.py "your SMS text"`. It shows what was understood and prints a sample you can contribute (replace real digits and names with made-up ones first). Then use [Verify my bank](https://github.com/ghosharnab00/spendmap/issues/new?template=verify-bank.md) to tell us it works.

**Your bank missing or read wrongly?** [Request it](https://github.com/ghosharnab00/spendmap/issues/new?template=bank-request.md). You only need one redacted example message.

See [docs/banks.md](docs/banks.md). Adding a bank takes about ten minutes: one entry in `banks.py`, two made-up sample messages, and the tests do the rest. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Architecture, email backup and roadmap

[docs/architecture.md](docs/architecture.md), [docs/email-backup.md](docs/email-backup.md) and [docs/roadmap.md](docs/roadmap.md).

## Where your data lives, and backups

Everything is in the `data/` folder next to `server.py` (ignored by git):

| File | What it is |
|---|---|
| `data/state.json` | all transactions, your rules and categories |
| `data/backups/hourly/` | hourly copies, the last 48 are kept |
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

Rules can also have conditions, set through the API (`POST /api/settings` with `add_rule`): `max_amount`, `min_amount`, `direction` (`debit` or `credit`), `date_from`, `date_to`, `days` (days of the month, for example `[1, 5]`), `multiple_of` (round amounts), and `position` (`end` for a low-priority fallback, `after_builtin` to rank just below the built-in rules). Examples: treat every small UPI payment as food, label everything in a date range as a wedding or a trip, or file round-amount debits on the 1st and 5th as monthly SIPs.

Self transfers between your own accounts (same amount, opposite direction, one day apart, different banks) are paired and excluded from income and spending.

## Teaching it a new SMS layout

1. Add a made-up example of the message (fake amount, fake name) to `tests/test_sms_parser.py`.
2. Run `python3 -I tests/test_sms_parser.py` and adjust `sms_parser.py` until it passes.
3. If a message never names its bank and the Shortcut cannot supply a sender, add a hint to `LAYOUT_HINTS`.
4. Use the dashboard's `/api/reparse` (POST) to re-read already stored messages with the new parser.

Never commit real messages. Keep test data synthetic.

## Known limits

- It reads only what the banks text you. Banks do not text every transaction, so totals can be incomplete. From 1 Jan 2027, banks no longer have to send an SMS for payments of Rs 500 or less; see [docs/email-backup.md](docs/email-backup.md) for using bank alert emails as an optional second source.
- Credit card swipes appear only if the card issuer's SMS are included. The bank's card bill payment shows as "Card Bill".
- Many UPI debits have no merchant in the SMS, so they show as "Unknown" until you categorise them.
- The iPhone Shortcut route needs iCloud sync, which can lag by a few minutes.
- Reading the Mac's own Messages app directly (an optional switch in the Setup tab) needs Full Disk Access and did not work reliably in testing, because macOS attributed the access to the Python program rather than the launcher app. Use the iPhone route.

## License

MIT, see [LICENSE](LICENSE). This is personal-finance software provided as is, with no warranty. It is not financial advice.
