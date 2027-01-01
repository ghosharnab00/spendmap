#!/usr/bin/env python3
"""Spend Map: local-only server.

Binds to 127.0.0.1 only. Data lives in ./data/state.json (never leaves this Mac).
Live feeds:
  1. Inbox file (written by an iPhone Shortcut into iCloud Drive) - no special permission.
  2. Optional Messages database watcher (needs Full Disk Access, off by default).
  3. Paste box / API for backfill.
"""
import argparse
import csv
import io
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import email_parser
import sms_parser
import ask

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
DATA_DIR = os.environ.get("SPENDMAP_DATA", os.path.join(HERE, "data"))
STATE_PATH = os.path.join(DATA_DIR, "state.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
ICLOUD_INBOX = os.path.expanduser(
    "~/Library/Mobile Documents/com~apple~CloudDocs/SpendMap/bank-sms.txt")
MESSAGES_DB = os.path.expanduser("~/Library/Messages/chat.db")
ICLOUD_ROOT = os.path.dirname(os.path.dirname(ICLOUD_INBOX))
ICLOUD_BACKUPS = os.path.join(os.path.dirname(ICLOUD_INBOX), "backups")
OFFSITE_DISABLED = False  # set by --no-watch (tests) so a test run can never touch the real second copy
BACKUP_STATUS = {"last_copy": None, "folder": None, "error": None, "recovered": None}


def default_offsite():
    """Second copy of your data. On a Mac with iCloud Drive it is iCloud Drive/SpendMap/backups."""
    return ICLOUD_BACKUPS if os.path.isdir(ICLOUD_ROOT) else ""

LOCK = threading.RLock()

DEFAULT_CATEGORIES = [
    # name, kind, color
    ("Food & Dining", "spend", "#e08a3c"),
    ("Groceries & Quick Commerce", "spend", "#5a9e6f"),
    ("Transport & Fuel", "spend", "#4f8fc0"),
    ("Shopping", "spend", "#9b6bc7"),
    ("Subscriptions & AI", "spend", "#3fb3b3"),
    ("Bills & Utilities", "spend", "#7a8aa0"),
    ("Insurance", "spend", "#b58f4a"),
    ("Health", "spend", "#d76b8e"),
    ("Travel & Trips", "spend", "#d4a72c"),
    ("Entertainment", "spend", "#8e7bd1"),
    ("Rent & Housing", "spend", "#a37b5c"),
    ("Parents & Family", "spend", "#c9788a"),
    ("Card Bill", "spend", "#6d7f99"),
    ("EMI & Loans", "spend", "#8a6f6f"),
    ("Cash", "spend", "#98a05a"),
    ("Fees & Charges", "spend", "#999999"),
    ("Uncategorised", "spend", "#b0b0b0"),
    ("Investments", "invest", "#2f7d5b"),
    ("Salary", "income", "#2e8b57"),
    ("Interest", "income", "#4ba37a"),
    ("Refunds", "income", "#6bb592"),
    ("Other Income", "income", "#82c0a0"),
    ("Self Transfer", "transfer", "#c7c7c7"),
]

# Order matters: first match wins. Patterns are case-insensitive, '|' separates alternatives.
DEFAULT_RULES = [
    ("groww|zerodha|kuvera|mutual fund|bse star|iccl|indian clearing|nach.*mf|sip|coin by|nifty|index fund", "Investments"),
    ("lic of india|lic premium|insurance|policybazaar|hdfc life|star health|acko|digit insur", "Insurance"),
    ("blinkit|zepto|bigbasket|instamart|dmart|jiomart|grofers|swiggy instamart|milkbasket|country delight", "Groceries & Quick Commerce"),
    ("swiggy|zomato|restaurant|cafe|dominos|mcdonald|kfc|starbucks|pizza|biryani|barbeque|eatfit|burger|bakery|dining|dunzo", "Food & Dining"),
    ("uber|ola cabs|olacabs|rapido|irctc|redbus|metro|petrol|fuel|hpcl|iocl|bpcl|indian oil|shell|fastag|nammayatri|namma yatri|parking", "Transport & Fuel"),
    ("amazon|flipkart|myntra|ajio|nykaa|meesho|decathlon|croma|reliance retail|tatacliq", "Shopping"),
    ("anthropic|claude|openai|chatgpt|netflix|spotify|youtube|google play|google one|apple.com|icloud|hotstar|prime video|notion|canva|adobe|github|linkedin", "Subscriptions & AI"),
    ("electricity|bescom|tata power|broadband|airtel|jio|vodafone|vi prepaid|recharge|piped gas|water bill|act fibernet|bsnl|bill ?desk|bbps", "Bills & Utilities"),
    ("pharmacy|apollo|1mg|pharmeasy|hospital|clinic|medplus|practo|diagnostic|lab", "Health"),
    ("makemytrip|goibibo|ixigo|hotel|oyo|airbnb|cleartrip|indigo|air india|vistara|akasa|bike rental|zoomcar|resort|trek", "Travel & Trips"),
    ("bookmyshow|pvr|inox|steam|playstation|district", "Entertainment"),
    ("credit card|icicicard|card bill|card payment|cred club|cred\\.club|cc payment|icici card|ccbp", "Card Bill"),
    ("atm|cash wdl|cash withdrawal|nfs", "Cash"),
    ("emi|loan|bajaj fin|home credit", "EMI & Loans"),
    ("rent|housing|nobroker|nestaway|society maintenance", "Rent & Housing"),
    ("salary|payroll|sal cr", "Salary"),
    ("interest|int\\.pd|int pd|int credit|int\\.credit", "Interest"),
    ("refund|reversal|reversed", "Refunds"),
    ("charges|penalty|sms chg|amc|annual fee|processing fee|gst on|service fee", "Fees & Charges"),
]


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def fresh_state():
    return {
        "version": 1,
        "transactions": {},
        "review": {},
        "settings": {
            "categories": [{"name": n, "kind": k, "color": c} for n, k, c in DEFAULT_CATEGORIES],
            "rules": [{"pattern": p, "category": c, "builtin": True} for p, c in DEFAULT_RULES],
            "inbox_path": ICLOUD_INBOX,
            "messages_enabled": False,
            "monthly_budget": None,
            "auto_refresh": False,
            "refresh_shortcut": "SpendMap Backfill",
            "offsite_backup_dir": default_offsite(),
            "ai_mode": "offline",
            "ai_send_transactions": False,
            "account_labels": {},
        },
        "meta": {"inbox_mtime": 0, "inbox_size": 0, "messages_rowid": 0},
    }


STATE = fresh_state()
REFRESH = {"running": False, "last_start": None, "last_end": None, "last_ok": None, "message": ""}
WATCH_STATUS = {"inbox": "not checked", "messages": "off", "last_ingest": None}


# ---------------------------------------------------------------- storage
def load_state():
    global STATE
    os.makedirs(DATA_DIR, exist_ok=True)
    loaded = None
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except Exception as e:
            bad = STATE_PATH + ".damaged-" + time.strftime("%Y%m%d-%H%M%S")
            shutil.copy2(STATE_PATH, bad)
            loaded = recover_state(f"state.json could not be read ({e}); damaged file kept as {os.path.basename(bad)}")
    else:
        loaded = recover_state("no state.json found")
    if loaded is not None:
        base = fresh_state()
        for k in base:
            loaded.setdefault(k, base[k])
        for k, v in base["settings"].items():
            loaded["settings"].setdefault(k, v)
        # built-in rules always come from the code (so improvements reach saved data); user rules are kept
        rules = loaded["settings"]["rules"]
        first_builtin = next((i for i, r in enumerate(rules) if r.get("builtin")), len(rules))
        head = [r for r in rules[:first_builtin] if not r.get("builtin")]
        tail = [r for r in rules[first_builtin:] if not r.get("builtin")]
        loaded["settings"]["rules"] = head + base["settings"]["rules"] + tail
        have = {c["name"] for c in loaded["settings"]["categories"]}
        loaded["settings"]["categories"] += [c for c in base["settings"]["categories"] if c["name"] not in have]
        STATE = loaded


def _tx_count(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return len(d.get("transactions", {})), d
    except Exception:
        return -1, None


def recover_state(reason):
    """Find the best backup (most transactions, then newest) and use it. Returns the state or None."""
    cands = []
    for root in (BACKUP_DIR, "" if OFFSITE_DISABLED else default_offsite(), os.environ.get("SPENDMAP_EXTRA_BACKUP") or ""):
        if not root or not os.path.isdir(root):
            continue
        for dp, _dn, fns in os.walk(root):
            for fn in fns:
                if fn.endswith(".json") and not fn.startswith("spendmap-suspect"):
                    cands.append(os.path.join(dp, fn))
    best = None
    for c in cands:
        n, d = _tx_count(c)
        if n >= 0 and (best is None or (n, os.path.getmtime(c)) > (best[0], best[1])):
            best = (n, os.path.getmtime(c), c, d)
    if not best or best[0] == 0:
        return None
    BACKUP_STATUS["recovered"] = f"{reason}. Restored {best[0]} transactions from {best[2]}"
    print("RECOVERED:", BACKUP_STATUS["recovered"], flush=True)
    return best[3]


def offsite_copy():
    """Second copy outside the data folder (iCloud Drive by default). Never raises."""
    d = STATE["settings"].get("offsite_backup_dir")
    if not d or OFFSITE_DISABLED:
        return
    try:
        d = os.path.expanduser(d)
        os.makedirs(d, exist_ok=True)
        latest = os.path.join(d, "spendmap-latest.json")
        new_n = len(STATE["transactions"])
        old_n = _tx_count(latest)[0]
        if old_n >= 20 and new_n < old_n // 2:
            # something is wrong (empty or truncated state): keep the good copy, park this one aside
            shutil.copyfile(STATE_PATH, os.path.join(d, "spendmap-suspect-" + time.strftime("%Y%m%d-%H%M%S") + ".json"))
            BACKUP_STATUS["error"] = f"Skipped overwriting the good copy ({old_n} transactions) with a state of only {new_n}."
            return
        for name in ("spendmap-latest.json", f"spendmap-{time.strftime('%Y%m%d')}.json", f"spendmap-{time.strftime('%Y%m')}-month.json"):
            tmp = os.path.join(d, name + ".tmp")
            shutil.copyfile(STATE_PATH, tmp)
            os.replace(tmp, os.path.join(d, name))
        days = sorted(f for f in os.listdir(d) if re.fullmatch(r"spendmap-\d{8}\.json", f))
        for old in days[:-30]:
            os.remove(os.path.join(d, old))
        BACKUP_STATUS.update(last_copy=now_iso(), folder=d, error=None)
    except Exception as e:
        BACKUP_STATUS["error"] = str(e)


def save_state():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(STATE, f, ensure_ascii=False)
    if os.path.exists(STATE_PATH):
        stamp = time.strftime("%Y%m%d")
        bk = os.path.join(BACKUP_DIR, f"state-{stamp}.json")
        if not os.path.exists(bk):
            shutil.copy2(STATE_PATH, bk)
            files = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith("state-") and f.endswith(".json"))
            for old in files[:-14]:
                os.remove(os.path.join(BACKUP_DIR, old))
        # hourly snapshots of the last two days, so a mistake can be undone the same day
        hdir = os.path.join(BACKUP_DIR, "hourly")
        os.makedirs(hdir, exist_ok=True)
        hk = os.path.join(hdir, f"state-{time.strftime('%Y%m%d-%H')}.json")
        if not os.path.exists(hk):
            shutil.copy2(STATE_PATH, hk)
            for old in sorted(os.listdir(hdir))[:-48]:
                os.remove(os.path.join(hdir, old))
        # one snapshot per month, kept forever
        mdir = os.path.join(BACKUP_DIR, "monthly")
        os.makedirs(mdir, exist_ok=True)
        mk = os.path.join(mdir, f"state-{time.strftime('%Y%m')}.json")
        if not os.path.exists(mk):
            shutil.copy2(STATE_PATH, mk)
        # optional second copy somewhere else (e.g. an external drive): SPENDMAP_EXTRA_BACKUP=/path
        extra = os.environ.get("SPENDMAP_EXTRA_BACKUP")
        if extra and os.path.isdir(extra):
            shutil.copy2(STATE_PATH, os.path.join(extra, f"spendmap-state-{time.strftime('%Y%m%d')}.json"))
    os.replace(tmp, STATE_PATH)
    offsite_copy()


def bump():
    STATE["version"] += 1
    save_state()


# ------------------------------------------------------------ categorising
def category_kinds():
    return {c["name"]: c["kind"] for c in STATE["settings"]["categories"]}


_RX_CACHE = {}


def _compile(pattern):
    """Leading word boundary on every alternative; trailing too for short plain words
    (so 'lab' never matches inside 'available')."""
    rx = _RX_CACHE.get(pattern)
    if rx is None:
        alts = []
        for a in re.split(r"(?<!\\)\|", pattern):
            a = a.strip()
            if not a:
                continue
            alts.append((r"\b" + a + r"\b") if (len(a) <= 4 and a.isalpha()) else (r"\b" + a))
        try:
            rx = re.compile("|".join(alts)) if alts else None
        except re.error:
            rx = re.compile(re.escape(pattern))
        _RX_CACHE[pattern] = rx
    return rx


def match_rule(merchant, raw, amount=None, direction=None, date=None):
    low = f"{merchant} {sms_parser.narration(raw)}".lower()
    for r in STATE["settings"]["rules"]:
        if amount is not None:
            if r.get("max_amount") is not None and amount > r["max_amount"]:
                continue
            if r.get("min_amount") is not None and amount < r["min_amount"]:
                continue
        if r.get("direction") and direction and r["direction"] != direction:
            continue
        if date and ((r.get("date_from") and date < r["date_from"]) or (r.get("date_to") and date > r["date_to"])):
            continue
        if date and r.get("days") and int(date[8:10]) not in r["days"]:
            continue
        if amount is not None and r.get("multiple_of") and amount % r["multiple_of"] != 0:
            continue
        rx = _compile(r["pattern"])
        if rx and rx.search(low):
            return r["category"]
    return None


def user_rule_pattern(merchant):
    return re.escape(merchant.lower())


def computed_transactions():
    """Return list of tx dicts with category/kind resolved, self-transfers paired."""
    kinds = category_kinds()
    txs = []
    for t in STATE["transactions"].values():
        x = dict(t)
        cat = t.get("cat")
        if not cat:
            cat = match_rule(t.get("merchant", ""), t.get("raw", ""), t.get("amount"), t.get("direction"), t.get("date"))
        if not cat:
            cat = "Other Income" if t["direction"] == "credit" else "Uncategorised"
        x["category"] = cat
        x["kind"] = kinds.get(cat, "spend")
        txs.append(x)
    # pair self transfers: same amount, opposite direction, different bank, within 1 day
    debits = [x for x in txs if x["direction"] == "debit" and not STATE["transactions"][x["id"]].get("cat")]
    credits = [x for x in txs if x["direction"] == "credit" and not STATE["transactions"][x["id"]].get("cat")]
    used = set()
    for d in debits:
        for c in credits:
            if c["id"] in used or c["bank"] == d["bank"] or abs(c["amount"] - d["amount"]) > 0.005:
                continue
            if abs(_days(c["date"]) - _days(d["date"])) <= 1:
                for z in (c, d):
                    z["category"], z["kind"] = "Self Transfer", "transfer"
                used.add(c["id"])
                break
    txs.sort(key=lambda x: (x["date"], x.get("received") or "", x["id"]), reverse=True)
    return txs


def _days(iso):
    y, m, d = (int(p) for p in iso.split("-"))
    import datetime as dt
    return dt.date(y, m, d).toordinal()


# ------------------------------------------------- refresh from the Mac's own Messages
def run_refresh():
    """Run the iCloud-synced Shortcut on this Mac. Only one run at a time. Safe to call repeatedly."""
    if REFRESH["running"]:
        return False
    REFRESH.update(running=True, last_start=now_iso(), message="Running the Shortcut on this Mac")

    def work():
        name = STATE["settings"].get("refresh_shortcut") or "SpendMap Backfill"
        try:
            r = subprocess.run(["/usr/bin/shortcuts", "run", name], capture_output=True, text=True, timeout=600)
            ok = r.returncode == 0
            msg = (r.stderr or r.stdout or "").strip()[:200]
        except FileNotFoundError:
            ok, msg = False, "The shortcuts command is not available on this Mac."
        except subprocess.TimeoutExpired:
            ok, msg = False, "The Shortcut took more than 10 minutes. Shorten its date window."
        except Exception as e:
            ok, msg = False, str(e)
        REFRESH.update(running=False, last_end=now_iso(), last_ok=ok, message=msg or ("Done" if ok else "Failed"))

    threading.Thread(target=work, daemon=True).start()
    return True


# ---------------------------------------------------------------- ingest
def ingest_blob(blob, source):
    txs, reviews, skipped = sms_parser.parse_blob(blob)
    added = dup = replaced = 0
    with LOCK:
        for t in txs:
            if t["id"] in STATE["transactions"]:
                dup += 1
                continue
            # the same payment may already be here from the bank's email: keep the SMS (it has more detail)
            twin = email_parser.find_twin(STATE["transactions"], t, only_source="email")
            if twin:
                del STATE["transactions"][twin["id"]]
                replaced += 1
            t["source"] = source
            t["ingested"] = now_iso()
            STATE["transactions"][t["id"]] = t
            added += 1
        new_review = 0
        for r in reviews:
            if r["id"] not in STATE["review"] and r["id"] not in STATE["transactions"]:
                r["ingested"] = now_iso()
                STATE["review"][r["id"]] = r
                new_review += 1
        if added or new_review:
            WATCH_STATUS["last_ingest"] = now_iso()
            bump()
    out = {"added": added, "duplicates": dup, "review": new_review, "skipped": skipped}
    if replaced:
        out["replaced_email"] = replaced
    return out


def ingest_emails(emails):
    """Add bank alert emails when no SMS has already covered the same payment."""
    added = dup = matched = skipped = 0
    items = emails if isinstance(emails, list) else []
    with LOCK:
        for em in items[:100]:
            t = email_parser.parse_email(em)
            if not t:
                skipped += 1
                continue
            if t["id"] in STATE["transactions"]:
                dup += 1
                continue
            if email_parser.find_twin(STATE["transactions"], t):
                matched += 1
                continue
            t["ingested"] = now_iso()
            STATE["transactions"][t["id"]] = t
            added += 1
        if added:
            WATCH_STATUS["last_ingest"] = now_iso()
            bump()
    return {"added": added, "duplicates": dup, "matched_sms": matched, "skipped": skipped}


def ensure_inbox():
    """Create the iCloud folder and an empty inbox file so the Shortcut can append to it."""
    try:
        path = STATE["settings"].get("inbox_path") or ICLOUD_INBOX
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            open(path, "a").close()
    except Exception:
        pass


def compact_inbox(path, min_bytes=512 * 1024):
    """The Shortcut appends the same recent messages again on every run. Drop exact duplicates so the
    file stays small (everything is already stored in state.json). Returns (bytes_before, bytes_after)."""
    st = os.stat(path)
    if st.st_size < min_bytes or time.time() - st.st_mtime < 10:  # leave a file that is being written alone
        return st.st_size, st.st_size
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        blob = f.read()
    if "#SMS#" not in blob:
        return st.st_size, st.st_size
    seen, keep = set(), []
    for chunk in blob.split("#SMS#"):
        c = chunk.strip()
        if c and c not in seen:
            seen.add(c)
            keep.append(c)
    new = "".join("#SMS#\n" + c + "\n" for c in keep)
    if len(new.encode("utf-8")) >= st.st_size:
        return st.st_size, st.st_size
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(tmp, path)
    return st.st_size, os.stat(path).st_size


def watch_inbox():
    ensure_inbox()
    while True:
        try:
            with LOCK:
                path = STATE["settings"].get("inbox_path") or ICLOUD_INBOX
                meta = STATE["meta"]
            if os.path.exists(path):
                st = os.stat(path)
                if st.st_mtime != meta.get("inbox_mtime") or st.st_size != meta.get("inbox_size"):
                    if st.st_size <= 8 * 1024 * 1024:
                        with open(path, "r", encoding="utf-8", errors="replace") as f:
                            blob = f.read()
                        ingest_blob(blob, "inbox")
                        try:
                            compact_inbox(path)
                            st = os.stat(path)
                        except Exception:
                            pass
                    with LOCK:
                        STATE["meta"]["inbox_mtime"] = st.st_mtime
                        STATE["meta"]["inbox_size"] = st.st_size
                        save_state()
                WATCH_STATUS["inbox"] = f"watching ({os.path.basename(os.path.dirname(path))}/{os.path.basename(path)})"
            else:
                WATCH_STATUS["inbox"] = "waiting: file not created yet (Shortcut has not run)"
        except PermissionError:
            WATCH_STATUS["inbox"] = "no permission to read the inbox folder (allow it in System Settings > Privacy)"
        except Exception as e:  # keep the watcher alive
            WATCH_STATUS["inbox"] = f"error: {e}"
        time.sleep(3)


def _decode_attr(blob):
    """Extract text from a Messages attributedBody blob (best effort)."""
    if not blob:
        return None
    try:
        part = blob.split(b"NSString")[1][5:]
        if part[0] == 0x81:
            ln = int.from_bytes(part[1:3], "little")
            part = part[3:3 + ln]
        else:
            ln = part[0]
            part = part[1:1 + ln]
        return part.decode("utf-8", "ignore")
    except Exception:
        return None


def watch_messages():
    """Optional: read ONLY messages from bank sender IDs. Needs Full Disk Access."""
    like = " or ".join(["upper(h.id) like ?"] * 3)
    args = ["%PNB%", "%DBS%", "%PUNJAB%"]
    while True:
        try:
            with LOCK:
                enabled = STATE["settings"].get("messages_enabled")
                last = STATE["meta"].get("messages_rowid", 0)
            if not enabled:
                WATCH_STATUS["messages"] = "off"
                time.sleep(5)
                continue
            con = sqlite3.connect(f"file:{MESSAGES_DB}?mode=ro", uri=True, timeout=3)
            rows = con.execute(
                f"select m.ROWID, m.text, m.attributedBody, h.id, "
                f"datetime(m.date/1000000000 + 978307200, 'unixepoch', 'localtime') "
                f"from message m join handle h on m.handle_id = h.ROWID "
                f"where m.ROWID > ? and m.is_from_me = 0 and ({like}) order by m.ROWID",
                [last] + args,
            ).fetchall()
            con.close()
            maxrow = last
            for rowid, text, attr, sender, when in rows:
                body = text or _decode_attr(attr)
                maxrow = max(maxrow, rowid)
                if body:
                    ingest_blob(f"#SMS#\nSender: {sender}\nDate: {when.replace(' ', 'T')}\n{body}", "messages")
            with LOCK:
                STATE["meta"]["messages_rowid"] = maxrow
                save_state()
            WATCH_STATUS["messages"] = "watching"
        except sqlite3.OperationalError as e:
            WATCH_STATUS["messages"] = f"no access ({e}). Grant Full Disk Access or use the Shortcut feed."
        except Exception as e:
            WATCH_STATUS["messages"] = f"error: {e}"
        time.sleep(4)


# ------------------------------------------------------------------ HTTP
ALLOWED_HOSTS = set()
_TS = {"at": 0.0, "host": ""}


def tailscale_host():
    """This Mac's name on your Tailscale network (like my-mac.tail1234.ts.net), or "". Cached for 30 s."""
    if time.time() - _TS["at"] < 30:
        return _TS["host"]
    _TS["at"] = time.time()
    _TS["host"] = ""
    for exe in ("tailscale", "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        try:
            out = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=5).stdout
            name = (json.loads(out).get("Self") or {}).get("DNSName", "").rstrip(".").lower()
            if name.endswith(".ts.net"):
                _TS["host"] = name
                break
        except Exception:
            continue
    return _TS["host"]


def host_kind(host, local=None, ts=None):
    """'local' for this computer, 'remote' for your own Tailscale name, else None (refuse)."""
    local = ALLOWED_HOSTS if local is None else local
    host = (host or "").lower()
    if host in local:
        return "local"
    ts = tailscale_host() if ts is None else ts
    if ts and host.split(":")[0] == ts:
        return "remote"
    return None
AUTH_OK = set()   # Authorization headers already verified (avoids re-hashing on every poll)


def auth_path():
    return os.path.join(DATA_DIR, "auth.json")


def auth_enabled():
    return os.path.exists(auth_path())


def set_password(pw):
    import hashlib, secrets
    salt = secrets.token_bytes(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 300_000)
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(auth_path(), "w") as f:
        json.dump({"user": "spendmap", "salt": salt.hex(), "hash": h.hex()}, f)
    os.chmod(auth_path(), 0o600)


def check_auth(header):
    import base64, hashlib, hmac
    if header in AUTH_OK:
        return True
    try:
        scheme, b64 = (header or "").split(" ", 1)
        user, _, pw = base64.b64decode(b64).decode().partition(":")
        a = json.load(open(auth_path()))
        h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(a["salt"]), 300_000)
        ok = scheme.lower() == "basic" and user == a["user"] and hmac.compare_digest(h.hex(), a["hash"])
    except Exception:
        ok = False
    if ok:
        AUTH_OK.add(header)
    return ok


class Handler(BaseHTTPRequestHandler):
    server_version = "SpendMap/1.0"

    def log_message(self, *a):
        pass

    def _host_ok(self):
        return host_kind(self.headers.get("Host")) is not None

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 10 * 1024 * 1024:
            raise ValueError("too large")
        return self.rfile.read(n).decode("utf-8", "replace") if n else ""

    def _need_login(self):
        if host_kind(self.headers.get("Host")) == "remote" and not auth_enabled():
            body = (b"Remote access is off until you set a password. On the Mac, run: python3 server.py --set-password "
                    b"(then restart Spend Map).")
            self.send_response(403)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return True
        if auth_enabled() and not check_auth(self.headers.get("Authorization")):
            body = b"Login required"
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Spend Map", charset="UTF-8"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return True
        return False

    def do_GET(self):
        if not self._host_ok():
            return self._json({"error": "bad host"}, 403)
        if self._need_login():
            return
        path = urlparse(self.path).path
        if path == "/api/version":
            return self._json({"version": STATE["version"]})
        if path == "/api/state":
            with LOCK:
                return self._json({
                    "version": STATE["version"],
                    "transactions": computed_transactions(),
                    "review": list(STATE["review"].values()),
                    "settings": STATE["settings"],
                    "status": dict(WATCH_STATUS),
                    "inbox_path": STATE["settings"].get("inbox_path"),
                    "ai": {"claude_key_found": ask.claude_available(), "model": ask.MODEL},
                    "refresh": dict(REFRESH),
                    "backup": {**BACKUP_STATUS, "data_dir": DATA_DIR},
                })
        if path == "/api/export.json":
            with LOCK:
                data = json.dumps(STATE, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Disposition", "attachment; filename=spendmap-backup.json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/export.csv":
            with LOCK:
                txs = computed_transactions()
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["date", "bank", "account", "direction", "amount", "merchant", "category", "kind", "balance"])
            for t in txs:
                w.writerow([t["date"], t["bank"], t.get("account") or "", t["direction"], t["amount"],
                            t["merchant"], t["category"], t["kind"], t.get("balance") or ""])
            data = buf.getvalue().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv")
            self.send_header("Content-Disposition", "attachment; filename=spendmap.csv")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        # static
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        full = os.path.normpath(os.path.join(STATIC, rel))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            return self._json({"error": "not found"}, 404)
        data = open(full, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(full)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        # CSRF / DNS-rebinding guard: custom header forces a CORS preflight we never grant.
        if not self._host_ok() or self.headers.get("X-SpendMap") != "1":
            return self._json({"error": "forbidden"}, 403)
        if self._need_login():
            return
        path = urlparse(self.path).path
        try:
            payload = json.loads(self._body() or "{}")
        except Exception:
            return self._json({"error": "bad json"}, 400)

        with LOCK:
            if path == "/api/ingest":
                return self._json(ingest_blob(payload.get("text", ""), payload.get("source", "paste")))

            if path == "/api/ingest-email":
                return self._json(ingest_emails(payload.get("emails")))

            if path == "/api/backup":
                save_state()
                return self._json({"ok": True, "backup": dict(BACKUP_STATUS)})

            if path == "/api/refresh":
                started = run_refresh()
                return self._json({"started": started, "refresh": dict(REFRESH)})

            if path == "/api/ask":
                q = (payload.get("question") or "").strip()[:500]
                if not q:
                    return self._json({"error": "Type a question first."}, 400)
                txs = computed_transactions()
                mode = STATE["settings"].get("ai_mode", "offline")
                try:
                    if mode == "claude" and ask.claude_available():
                        text = ask.answer_claude(q, txs, STATE["settings"].get("ai_send_transactions", False))
                        return self._json({"answer": text, "mode": "claude"})
                    text = ask.answer_offline(q, txs, STATE["settings"]["categories"])
                    return self._json({"answer": text, "mode": "offline"})
                except RuntimeError as e:
                    return self._json({"answer": ask.answer_offline(q, txs, STATE["settings"]["categories"]),
                                       "mode": "offline", "warning": str(e)})

            if path == "/api/reparse":
                # re-read every stored SMS with the current parser (keeps manual categories and email rows)
                changed = 0
                for tid in [k for k, v in STATE["transactions"].items()
                            if v.get("source") not in ("manual", "email") and sms_parser.is_future_notice(v.get("raw", ""))]:
                    del STATE["transactions"][tid]; changed += 1
                for t in STATE["transactions"].values():
                    if t.get("source") in ("manual", "email"):
                        continue
                    k, p2 = sms_parser.parse_sms(t.get("raw", ""), None, t.get("received"))
                    if k != "tx":
                        continue
                    for f in ("bank", "account", "merchant", "direction", "amount", "balance"):
                        if t.get(f) != p2.get(f) and not (f == "bank" and p2.get(f) == "Other" and t.get(f)):
                            t[f] = p2[f]; changed += 1
                if changed:
                    bump()
                return self._json({"changed": changed})

            if path == "/api/tx/category":
                t = STATE["transactions"].get(payload.get("id"))
                if not t:
                    return self._json({"error": "unknown tx"}, 404)
                cat = payload.get("category")
                if cat not in category_kinds():
                    return self._json({"error": "unknown category"}, 400)
                t["cat"] = cat
                if payload.get("remember") and t.get("merchant") and t["merchant"] != "Unknown":
                    STATE["settings"]["rules"].insert(
                        0, {"pattern": user_rule_pattern(t["merchant"]), "category": cat, "builtin": False})
                    # a rule supersedes older manual picks for the same merchant
                    for o in STATE["transactions"].values():
                        if o.get("merchant") == t["merchant"] and o["id"] != t["id"]:
                            o.pop("cat", None)
                bump()
                return self._json({"ok": True})

            if path == "/api/tx/clear":
                t = STATE["transactions"].get(payload.get("id"))
                if t:
                    t.pop("cat", None)
                    bump()
                return self._json({"ok": True})

            if path == "/api/tx/delete":
                if STATE["transactions"].pop(payload.get("id"), None):
                    bump()
                return self._json({"ok": True})

            if path == "/api/tx/add":
                try:
                    amount = float(payload["amount"])
                    direction = payload["direction"]
                    date = payload["date"]
                    bank = payload.get("bank", "DBS")
                    assert direction in ("debit", "credit") and amount > 0
                    _days(date)
                except Exception:
                    return self._json({"error": "need date, amount, direction"}, 400)
                import hashlib
                tid = hashlib.sha1(f"manual|{date}|{amount}|{payload.get('merchant')}|{now_iso()}".encode()).hexdigest()[:16]
                STATE["transactions"][tid] = {
                    "id": tid, "bank": bank, "account": payload.get("account"), "date": date,
                    "direction": direction, "amount": amount, "balance": None,
                    "merchant": (payload.get("merchant") or "Unknown")[:60], "ref": None,
                    "raw": payload.get("raw") or "manual entry", "received": None,
                    "source": "manual", "ingested": now_iso(),
                }
                if payload.get("review_id"):
                    STATE["review"].pop(payload["review_id"], None)
                bump()
                return self._json({"ok": True, "id": tid})

            if path == "/api/review/dismiss":
                STATE["review"].pop(payload.get("id"), None)
                bump()
                return self._json({"ok": True})

            if path == "/api/settings":
                s = STATE["settings"]
                for k in ("inbox_path", "messages_enabled", "account_labels", "ai_mode", "ai_send_transactions", "monthly_budget", "auto_refresh", "refresh_shortcut", "offsite_backup_dir"):
                    if k in payload:
                        s[k] = payload[k]
                if k := payload.get("add_rule"):
                    if k.get("pattern") and k.get("category") in category_kinds():
                        rule = {"pattern": k["pattern"].lower(), "category": k["category"], "builtin": False}
                        for extra in ("max_amount", "min_amount", "direction", "date_from", "date_to", "days", "multiple_of"):
                            if k.get(extra) not in (None, ""):
                                rule[extra] = k[extra]
                        if k.get("position") == "end":
                            s["rules"].append(rule)
                        elif k.get("position") == "after_builtin":
                            last = max((i for i, r in enumerate(s["rules"]) if r.get("builtin")), default=-1)
                            s["rules"].insert(last + 1, rule)
                        else:
                            s["rules"].insert(0, rule)
                if (k := payload.get("delete_rule")) is not None:
                    if 0 <= k < len(s["rules"]):
                        s["rules"].pop(k)
                if payload.get("add_category"):
                    c = payload["add_category"]
                    if c.get("name") and c.get("kind") in ("spend", "income", "invest", "transfer") \
                            and c["name"] not in category_kinds():
                        s["categories"].append({"name": c["name"][:40], "kind": c["kind"], "color": c.get("color", "#888888")})
                if "inbox_path" in payload:
                    STATE["meta"]["inbox_mtime"] = 0
                bump()
                return self._json({"ok": True})
        return self._json({"error": "not found"}, 404)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--data", help="data folder (default ./data)")
    ap.add_argument("--set-password", action="store_true", help="turn on the dashboard login (asks for a password)")
    ap.add_argument("--remove-password", action="store_true", help="turn the dashboard login off")
    ap.add_argument("--restore", help="restore transactions from a backup .json file, then exit")
    ap.add_argument("--no-watch", action="store_true", help="do not start feed watchers (tests)")
    args = ap.parse_args()
    global DATA_DIR, STATE_PATH, BACKUP_DIR
    if args.data:
        DATA_DIR = os.path.abspath(args.data)
        STATE_PATH = os.path.join(DATA_DIR, "state.json")
        BACKUP_DIR = os.path.join(DATA_DIR, "backups")
    ALLOWED_HOSTS.update({f"127.0.0.1:{args.port}", f"localhost:{args.port}"})
    if args.set_password:
        import getpass
        a, b = getpass.getpass("New password: "), getpass.getpass("Again: ")
        if not a or a != b:
            raise SystemExit("Passwords did not match. Nothing changed.")
        set_password(a)
        print("Login turned on. Username: spendmap. Restart Spend Map.")
        return
    if args.remove_password:
        if auth_enabled():
            os.remove(auth_path())
        print("Login turned off. Restart Spend Map.")
        return
    if args.restore:
        src = json.load(open(args.restore, encoding="utf-8"))
        load_state()
        added = 0
        for k, v in src.get("transactions", {}).items():
            if k not in STATE["transactions"]:
                STATE["transactions"][k] = v; added += 1
        for r in src.get("settings", {}).get("rules", []):
            if not r.get("builtin") and r not in STATE["settings"]["rules"]:
                STATE["settings"]["rules"].append(r)
        bump()
        print(f"Restored {added} transactions from {args.restore}.")
        return
    global OFFSITE_DISABLED
    OFFSITE_DISABLED = bool(args.no_watch)
    load_state()
    with LOCK:
        offsite_copy()  # make sure the second copy exists and is current at every start
    if not args.no_watch:
        threading.Thread(target=watch_inbox, daemon=True).start()
        threading.Thread(target=watch_messages, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Spend Map running at http://127.0.0.1:{args.port}  (data: {DATA_DIR})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
