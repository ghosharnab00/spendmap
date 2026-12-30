"""Parse Indian bank transaction SMS (DBS, PNB) into normalized transactions.

Design rules:
- Only messages that look like a bank transaction are kept. OTPs, promos and
  anything unrelated are dropped and never stored.
- Messages that look like a bank transaction but cannot be fully read go to a
  review list instead of being silently lost.
- The parser is format-tolerant (keyword based), because the exact SMS
  templates vary by channel (UPI, IMPS, card, ATM, ACH). Tune with real
  examples via tests/test_sms_parser.py.
"""
import hashlib
import banks
import re
import datetime as dt

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


SKIP_RE = re.compile(
    r"\b(otp|one[\s-]?time password|do not share|never share|pre-?approved|"
    r"apply now|click here|offer|cashback offer|login to|kyc|update your|"
    r"statement (?:for|is)|minimum amount due|total amount due|is due on|"
    r"will be due|reminder|mandate (?:created|registered)|e-?mandate)\b",
    re.I,
)
FUTURE_RE = re.compile(r"\b(?:to be debited|will be debited|standing instruction|is due (?:by|on)|due date|autopay (?:is )?(?:scheduled|due))\b", re.I)


def is_future_notice(text):
    """Upcoming-payment reminders are not transactions."""
    return bool(FUTURE_RE.search(text or ""))


DEBIT_RE = re.compile(r"\b(debited|debit|withdrawn|withdrawal|spent|purchase|paid|sent|transferred|dr)\b", re.I)
CREDIT_RE = re.compile(r"\b(credited|credit|deposited|received|refund(?:ed)?|cr)\b", re.I)
AMT = r"(?:rs\.?|inr|₹)\s*:?\s*([\d,]+(?:\.\d{1,2})?)"
AMT_RE = re.compile(AMT, re.I)
AMT_BARE_RE = re.compile(r"\b(?:debited|credited|debit|credit|dr|cr)\.?\s+(?:by|for|with)\s+([\d,]+(?:\.\d{1,2})?)", re.I)
BAL_RE = re.compile(
    r"(?:avl\.?|avail\.?|available|clear|ledger|total)?\s*bal(?:ance)?\.?\s*(?:is|:|-|=)?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d{1,2})?)",
    re.I,
)
ACCT_RE = re.compile(
    r"\b(?:a/?c|acct|account)\b\.?\s*(?:no\.?|number)?\s*[:\-]?\s*[xX*\.]*(\d{3,})"
    r"|\bending\s+(?:with\s+)?[xX*\.]*(\d{3,})"
    r"|\bcard\s*(?:no\.?)?\s*[xX*\.]+(\d{4})", re.I)
REF_RE = re.compile(r"(?:ref(?:erence)?\.?\s*(?:no\.?|number)?|rrn|utr|txn\s*id|upi\s*ref)\s*[:\-]?\s*(\d{6,})", re.I)

NOISE = {
    "upi", "dr", "cr", "p2a", "p2m", "p2p", "imps", "neft", "rtgs", "ach", "pos", "ecom",
    "to", "from", "by", "via", "ref", "refno", "no", "txn", "transfer", "trf", "payment",
    "paid", "sent", "bank", "ltd", "limited", "pvt", "private", "mob", "mobile", "inb",
    "payment from phone", "payment on cred", "upi payment", "oksbi", "okaxis", "okhdfcbank",
    "okicici", "ybl", "paytm", "ibl", "axl", "apl", "sbi", "icici", "hdfc", "axis",
}
CLEAN_TAIL = re.compile(
    r"\b(?:ref(?:no)?\.?|upi|utr|txn|if not you|call|avl|avail|bal|on \d|dated)\b.*$", re.I
)


def _num(s):
    return float(s.replace(",", ""))


def parse_date(text, fallback=None):
    """Find a transaction date in the SMS. Returns ISO date string or fallback."""
    t = text
    # 29-12-2026, 29/12/26, 29.12.26
    m = re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b", t)
    if m:
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
        y += 2000 if y < 100 else 0
        try:
            return dt.date(y, mo, d).isoformat()
        except ValueError:
            pass
    # 29-Dec-26, 29Dec2026, 29 Dec 2026
    m = re.search(r"\b(\d{1,2})[\s-]?([A-Za-z]{3})[a-z]*[\s,-]*(\d{2,4})\b", t)
    if m and m[2].lower() in MONTHS:
        d, mo, y = int(m[1]), MONTHS[m[2].lower()], int(m[3])
        y += 2000 if y < 100 else 0
        try:
            return dt.date(y, mo, d).isoformat()
        except ValueError:
            pass
    # 2026-12-29
    m = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", t)
    if m:
        try:
            return dt.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        except ValueError:
            pass
    return fallback


def detect_bank(sender, text):
    """Bank id from the SMS header, else from its wording. See banks.py to add a bank."""
    su = (sender or "").upper()
    if su:
        for key, bid in banks.SENDER_INDEX.items():
            if key in su:
                return bid
    for b in banks.BANKS:               # explicit bank names / signatures in the text
        if any(re.search(p, text, re.I) for p in b["names"]):
            return b["id"]
    for b in banks.BANKS:               # wording that only this bank uses
        if any(re.search(p, text, re.I) for p in b["layouts"]):
            return b["id"]
    return None


def _clean_name(raw):
    if not raw:
        return None
    parts = []
    for p in re.split(r"[/|]", raw):
        p = re.sub(r"^(?:neft|imps|rtgs|upi)\s+(?:from|to)\s+", "", p.strip(), flags=re.I)
        p = CLEAN_TAIL.sub("", p).strip(" .,-:")
        if p:
            parts.append(p)
    for p in parts:
        low = p.lower()
        if "@" in p:
            continue
        if re.fullmatch(r"[\d\W]+", p) or low in NOISE:
            continue
        if len(p) < 3:
            continue
        return re.sub(r"\s+", " ", p).strip()
    # fall back to UPI handle local part
    for p in parts:
        if "@" in p:
            return p.split("@")[0]
    return None


def extract_merchant(text, direction):
    flat = re.sub(r"\s+", " ", text)
    pats = []
    if direction == "debit":
        pats += [
            r"(?:trf|transfer(?:red)?|paid|sent|payment|pmt)\s+to\s+(?:vpa\s+)?([A-Za-z0-9@ &\.\-'/]{3,50})",
            r"\bto\s+vpa\s+([A-Za-z0-9@\.\-]{3,50})",
            r"\bat\s+([A-Za-z0-9 &\.\-']{3,40})",
        ]
    else:
        pats += [
            r"(?:from|by)\s+(?:vpa\s+)?([A-Za-z0-9@ &\.\-'/]{3,50})",
            r"(?:trf|transfer)\s+from\s+([A-Za-z0-9@ &\.\-'/]{3,50})",
        ]
    if direction == "debit":
        pats.insert(0, r"\bto\s+pay\s+([A-Za-z0-9 &\.\-']{3,30}?)\s+bill\b")
        pats.insert(0, r";\s*([A-Za-z0-9 &\.\-']{3,40}?)\s+credited\b")
        pats.insert(1, r"\bto\s+([A-Za-z][A-Za-z0-9@_ &\.\-']{2,40}?)\s+\(?(?:thru|through|via|using|on|ref|upi)\b")
    pats += [
        r"\bach\s*(?:d)?\s*-\s*([A-Za-z0-9 &\.']{3,40})",
        r"info[:\-]\s*([A-Za-z0-9@ &\.\-'/]{3,60})",
        r"\b(UPI/[A-Za-z0-9@ &\.\-'/]{3,70})",
        r"(?:narration|remarks?)[:\-]\s*([A-Za-z0-9@ &\.\-'/]{3,60})",
    ]
    for p in pats:
        m = re.search(p, flat, re.I)
        if m:
            name = _clean_name(m.group(1))
            if name:
                return name
    return None


def parse_sms(text, sender=None, received=None):
    """Return (kind, payload).

    kind: 'tx' (parsed), 'review' (bank-ish but unreadable), 'skip' (ignore).
    """
    body = re.sub(r"\s+", " ", (text or "").strip())
    if not body:
        return "skip", None
    if is_future_notice(body):
        return "skip", None
    bank = detect_bank(sender, body)
    if not bank:
        if re.search(r"\b(?:debited|credited)\b", body, re.I) and AMT_RE.search(body) and not SKIP_RE.search(body):
            bank = "Other"
        else:
            return "skip", None
    if SKIP_RE.search(body) and not re.search(r"\b(debited|credited)\b", body, re.I):
        return "skip", None

    work = body
    bal = None
    mb = BAL_RE.search(work)
    if mb:
        bal = _num(mb[1])
        work = work[: mb.start()] + " " + work[mb.end():]

    amts = AMT_RE.findall(work) or AMT_BARE_RE.findall(work)
    d = DEBIT_RE.search(work)
    c = CREDIT_RE.search(work)
    direction = None
    if d and c:
        direction = "debit" if d.start() < c.start() else "credit"
    elif d:
        direction = "debit"
    elif c:
        direction = "credit"

    base_date = parse_date(received or "", None) if received else None
    date = parse_date(body, base_date) or dt.date.today().isoformat()
    acct = ACCT_RE.search(body)
    last4 = ((acct[1] or acct[2] or acct[3])[-4:]) if acct else None
    ref_m = REF_RE.search(body)
    ref = ref_m[1] if ref_m else None

    looks_financial = bool(amts) or re.search(r"\b(debited|credited|a/?c)\b", body, re.I)
    if not amts or not direction:
        if looks_financial and re.search(r"\b(debited|credited|withdrawn|deposited|upi|a/?c)\b", body, re.I):
            return "review", {
                "id": hashlib.sha1(body.lower().encode()).hexdigest()[:16],
                "bank": bank, "raw": body, "sender": sender, "received": received,
                "reason": "could not read amount or direction",
            }
        return "skip", None

    amount = _num(amts[0])
    merchant = extract_merchant(work, direction)
    tid = hashlib.sha1(body.lower().encode()).hexdigest()[:16]
    return "tx", {
        "id": tid,
        "bank": bank,
        "account": last4,
        "date": date,
        "direction": direction,
        "amount": amount,
        "balance": bal,
        "merchant": merchant or "Unknown",
        "ref": ref,
        "raw": body,
        "received": received,
        "source": "sms",
    }


def split_blocks(blob):
    """Split an ingest blob into (sender, received, text) tuples.

    Format written by the iPhone Shortcut:
        #SMS#
        Sender: VM-PNBSMS
        Date: 2026-12-30T10:15:00+05:30
        <message text...>
    Plain paste (no marker): one SMS per blank-line separated paragraph.
    """
    out = []
    if "#SMS#" in blob:
        chunks = blob.split("#SMS#")
    else:
        chunks = re.split(r"\n\s*\n", blob)
    for ch in chunks:
        ch = ch.strip()
        if not ch:
            continue
        sender = received = None
        lines = ch.splitlines()
        keep = []
        for ln in lines:
            m = re.match(r"^\s*sender\s*:\s*(.+)$", ln, re.I)
            if m and sender is None and not keep:
                sender = m[1].strip()
                continue
            m = re.match(r"^\s*date\s*:\s*(.+)$", ln, re.I)
            if m and received is None and not keep:
                received = m[1].strip()
                continue
            keep.append(ln)
        text = "\n".join(keep).strip()
        if text:
            out.append((sender, received, text))
    return out


def parse_blob(blob):
    txs, reviews, skipped = [], [], 0
    for sender, received, text in split_blocks(blob):
        kind, p = parse_sms(text, sender, received)
        if kind == "tx":
            txs.append(p)
        elif kind == "review":
            reviews.append(p)
        else:
            skipped += 1
    return txs, reviews, skipped


def narration(raw):
    """Message text with balance and boilerplate removed, for category matching."""
    t = BAL_RE.sub(" ", raw or "")
    t = re.sub(r"if not you.*$", " ", t, flags=re.I)
    t = re.sub(r"\b(?:dear customer|your|a/?c|account|xx+\d+|x+\d+)\b", " ", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip()
