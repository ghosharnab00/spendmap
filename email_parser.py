"""Parse bank alert emails into normalized transactions (optional second source).

Currently supports two DBS "digibank alert" layouts for outgoing transfers:
  1. "Your funds transfer request for INR x from Account Number XXXXXXXX1234
      has been completed on 31-Dec-2026 ... The available balance in your
      account is INR y."
  2. "We have successfully transferred Rs. x from your account ending with
      XXXXXXXX1234 to pay PAYEE."

SMS stays the primary source. Email alerts fill in payments where the bank did
not send an SMS (for example, small payments after the 1 Jan 2027 RBI change).
"""
import datetime as dt
import hashlib
import re

import sms_parser

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MONEY = r"(?:INR|Rs\.?)\s*([\d,]+(?:\.\d+)?)"
DBS_SENDER_RE = re.compile(r"@(?:[\w-]+\.)*dbs\.com\b", re.I)
RE_TRANSFER = re.compile(
    rf"funds transfer request for {MONEY} from account number X*(\d{{4}}) "
    r"has been completed on (\d{1,2}-[A-Za-z]{3}-\d{4})",
    re.I,
)
RE_BALANCE = re.compile(rf"available balance in your account is {MONEY}", re.I)
RE_PAY = re.compile(
    rf"successfully transferred {MONEY} from your account ending with X*(\d{{4}}) "
    r"to pay ([A-Za-z0-9 &.'\-]{2,40}?)\s*\.",
    re.I,
)


def _sha16(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _num(s):
    return float(str(s).replace(",", ""))


def _ist_date(iso_str):
    if not iso_str:
        return None
    s = str(iso_str).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(IST).date().isoformat()


def parse_email(email):
    """Turn one email dict into a transaction dict, or None if not a known alert."""
    if not isinstance(email, dict):
        return None
    sender = str(email.get("from") or "")
    if not DBS_SENDER_RE.search(sender):
        return None
    body = re.sub(r"\s+", " ", str(email.get("body") or "")).strip()
    if not body:
        return None
    received = str(email["date"]) if email.get("date") else None
    email_id = email.get("id") or body
    tid = _sha16("email:" + str(email_id))

    m = RE_TRANSFER.search(body)
    if m:
        bal_m = RE_BALANCE.search(body)
        date = sms_parser.parse_date(m.group(3), None) or _ist_date(received)
        return {
            "id": tid,
            "bank": "DBS",
            "account": m.group(2),
            "date": date,
            "direction": "debit",
            "amount": _num(m.group(1)),
            "balance": _num(bal_m.group(1)) if bal_m else None,
            "merchant": "Unknown",
            "ref": None,
            "raw": body[:400],
            "received": received,
            "source": "email",
        }

    m = RE_PAY.search(body)
    if m:
        return {
            "id": tid,
            "bank": "DBS",
            "account": m.group(2),
            "date": _ist_date(received),
            "direction": "debit",
            "amount": _num(m.group(1)),
            "balance": None,
            "merchant": m.group(3).strip(),
            "ref": None,
            "raw": body[:400],
            "received": received,
            "source": "email",
        }

    return None


def _close(a, b):
    return a is not None and b is not None and abs(a - b) < 0.005


def find_twin(transactions, tx, only_source=None):
    """Find the same payment seen from another source (SMS vs email).

    Matches on bank, account (when both have one), direction, amount, and either
    the resulting balance or the same date when one side has no balance.
    """
    for existing in transactions.values():
        if existing.get("id") == tx.get("id"):
            continue
        if only_source and existing.get("source") != only_source:
            continue
        if (
            existing.get("bank") != tx.get("bank")
            or existing.get("direction") != tx.get("direction")
            or not _close(existing.get("amount"), tx.get("amount"))
        ):
            continue
        if tx.get("account") and existing.get("account") and tx["account"] != existing["account"]:
            continue
        if _close(existing.get("balance"), tx.get("balance")):
            return existing
        if (existing.get("balance") is None or tx.get("balance") is None) and existing.get("date") == tx.get("date"):
            return existing
    return None
