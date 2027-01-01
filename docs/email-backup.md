# Email backup (optional second source)

From 1 January 2027, RBI rules no longer require banks to send an SMS for payments of Rs 500 or less. Instant SMS stays mandatory above Rs 500. For smaller payments each bank chooses its own policy and may not charge for it. Reports differ on whether email alerts are required for small payments, so check with your bank. Many banks are expected to keep sending them where an email address is on file.

Spend Map stays local-first and SMS-first. On top of SMS, it now includes an optional email parser (`email_parser.py`) and endpoint (`POST /api/ingest-email`) so bank alert emails can fill in missing payments without creating duplicates.

## How deduplication works

SMS stays the primary source because it usually has more detail.

- When an email arrives, Spend Map checks if an existing transaction matches the same bank, account (when both sides have it), direction and amount, plus either the same balance or the same date when one side has no balance.
- If a match already exists from SMS, the email is counted as `matched_sms` and ignored.
- If the email arrives first and the SMS arrives later, the SMS replaces the email row (`replaced_email`).
- Sending the same email twice ignores the duplicate (`duplicates`).

## Current coverage and limits

Today `email_parser.py` recognises two DBS "digibank alert" layouts for outgoing transfers:

1. Funds transfer completion emails (`INR`/`Rs.` amount, last 4 digits, date, and available balance).
2. Pay-a-payee transfer emails (`Rs.` amount, last 4 digits, and payee name; date comes from the email timestamp in India time).

Known limits:
- DBS only sends emails for outgoing transfers (no credit alerts) and omits the payee name on plain funds transfers.
- Other banks are not added yet. Pull requests with synthetic samples in `tests/test_email_parser.py` are welcome.
- Make sure your email address is attached to your bank account, otherwise the bank sends no email alerts at all.

## API format

`POST /api/ingest-email` takes up to 100 emails per request. It uses the same local host check, `X-SpendMap: 1` header, and optional Basic auth login as the rest of `server.py`.

```json
{
  "emails": [
    {
      "id": "provider-message-id",
      "from": "DBS Bank <dbsbank@dbs.com>",
      "subject": "digibank alert",
      "date": "2026-12-30T15:42:09Z",
      "body": "plain text or stripped HTML body"
    }
  ]
}
```

Response:

```json
{
  "added": 0,
  "duplicates": 1,
  "matched_sms": 2,
  "skipped": 0
}
```

## Example: read-only Gmail script (optional)

Spend Map does not connect to your email account and ships with no cloud service. If you run a private instance yourself, a short read-only Google Apps Script can forward recent alert emails from your own Gmail account.

Two practical tips from testing with Gmail:
- `Gmail.Users.Messages.get` in Apps Script returns `body.data` as a byte array rather than a base64 string. Handle both cases when decoding.
- Use `newer_than:2d` with a 15-minute timer and a read-only Gmail scope (`gmail.readonly`). Store any credentials in Script properties, never inside the code.
