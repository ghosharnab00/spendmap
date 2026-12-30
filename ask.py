"""Ask Spend Map a question.

Two modes:
  1. Offline (default): a small rule-based engine that answers common questions from your own data.
     Nothing leaves your computer.
  2. Claude (optional, opt-in): sends a compact summary of your data plus your question to the
     Anthropic API and returns the answer. Needs your own key in the environment variable
     ANTHROPIC_API_KEY (or SPENDMAP_ANTHROPIC_KEY). The key is never stored in a file.
"""
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.request

MODEL = os.environ.get("SPENDMAP_MODEL", "claude-sonnet-5-6")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH_NAMES_LOW = []
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


MONTH_NAMES_LOW.extend(m.lower() for m in MONTH_NAMES)
MONTH_NAMES_LOW.extend(MONTHS)


def inr(n):
    n = round(float(n))
    s = f"{abs(n):,}"
    # Indian digit grouping
    digits = str(abs(n))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if n < 0 else "") + "Rs " + s


def signed(t):
    if t["kind"] == "income":
        return t["amount"] if t["direction"] == "credit" else -t["amount"]
    if t["kind"] in ("spend", "invest"):
        return t["amount"] if t["direction"] == "debit" else -t["amount"]
    return 0


def api_key():
    return os.environ.get("SPENDMAP_ANTHROPIC_KEY") or os.environ.get("ANTHROPIC_API_KEY")


def claude_available():
    return bool(api_key())


# ----------------------------------------------------------------- helpers
def acct_key(t, accts):
    if t.get("account"):
        return f'{t["bank"]} ....{t["account"]}'
    mine = [a for a in accts if a.startswith(t["bank"] + " ")]
    return mine[0] if len(mine) == 1 else None


def accounts(txs):
    return sorted({f'{t["bank"]} ....{t["account"]}' for t in txs if t.get("account")})


def month_range(q, txs):
    """Return (list of 'YYYY-MM' or None for all time, label)."""
    today = dt.date.today()
    months = sorted({t["date"][:7] for t in txs})
    latest = months[-1] if months else today.strftime("%Y-%m")
    low = q.lower()
    def shift(ym, d):
        y, m = map(int, ym.split("-")); k = y * 12 + (m - 1) + d
        return f"{k // 12}-{k % 12 + 1:02d}"
    cur = today.strftime("%Y-%m")
    if re.search(r"\ball time\b|\boverall\b|\bever\b|\bso far\b", low):
        return None, "all time"
    m = re.search(r"last (\d+) months?", low)
    if m:
        n = int(m.group(1))
        return [shift(latest, -i) for i in range(n)], f"the last {n} months"
    if "last month" in low or "previous month" in low:
        ym = shift(cur, -1)
        return [ym], f"last month ({MONTH_NAMES[int(ym[5:]) - 1]} {ym[:4]})"
    if "this month" in low or "current month" in low:
        return [cur], f"this month ({MONTH_NAMES[int(cur[5:]) - 1]} {cur[:4]})"
    pat = r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
    for m in re.finditer(pat, low):
        word = m.group(1)
        if word == "may" and not re.search(r"\b(in|of|for|during|on)\s+may\b|\bmay\s+20\d\d\b|^may\b", low):
            continue
        i = MONTHS.index(word[:3])
        y = re.search(r"\b(20\d{2})\b", low)
        yr = int(y.group(1)) if y else int(latest[:4])
        if not y and f"{yr}-{i + 1:02d}" > latest:
            yr -= 1
        return [f"{yr}-{i + 1:02d}"], f"{MONTH_NAMES[i]} {yr}"
    return [latest], (f"{MONTH_NAMES[int(latest[5:]) - 1]} {latest[:4]}" if months else "this month")


def pick_category(q, categories):
    low = q.lower()
    best = None
    for c in categories:
        name = c["name"]
        words = [w for w in re.split(r"[^a-z]+", name.lower()) if len(w) > 3 and w not in ("and",)]
        keys = set(words)
        if name.lower() in low or any(w in low for w in keys):
            best = best or name
            if name.lower() in low:
                return name
    alias = {"food": "Food & Dining", "eat": "Food & Dining", "restaurant": "Food & Dining", "swiggy": "Food & Dining",
             "zomato": "Food & Dining", "grocer": "Groceries & Quick Commerce", "blinkit": "Groceries & Quick Commerce",
             "uber": "Transport & Fuel", "cab": "Transport & Fuel", "petrol": "Transport & Fuel", "fuel": "Transport & Fuel",
             "emi": "EMI & Loans", "loan": "EMI & Loans", "rent": "Rent & Housing", "sip": "Investments",
             "mutual": "Investments", "salary": "Salary", "card": "Card Bill", "cash": "Cash", "atm": "Cash"}
    for k, v in alias.items():
        if k in low and any(c["name"] == v for c in categories):
            return v
    return best


# -------------------------------------------------------------- offline engine
def answer_offline(question, txs, categories):
    q = question.strip()
    low = q.lower()
    if not txs:
        return "There are no transactions yet. Run the iPhone Shortcut or paste a few SMS in Setup first."
    accts = accounts(txs)
    months, label = month_range(q, txs)
    pool = [t for t in txs if months is None or t["date"][:7] in months]
    # account filter
    for a in accts:
        bank, last4 = a.split(" ....")
        if bank.lower() in low or last4 in low:
            pool = [t for t in pool if acct_key(t, accts) == a]
            label += f" in {a}"
            break
    spend = [t for t in pool if t["kind"] == "spend"]
    income = [t for t in pool if t["kind"] == "income"]
    invest = [t for t in pool if t["kind"] == "invest"]
    cat = pick_category(q, categories)

    if re.search(r"\bbalance|how much (money )?do i have|\bworth\b", low):
        seen, lines = set(), []
        for t in txs:
            k = acct_key(t, accts)
            if k and k not in seen and t.get("balance") is not None:
                seen.add(k); lines.append(f"{k}: {inr(t['balance'])} (as of {t['date']})")
        total = sum(float(l.split(': Rs ')[1].split(' ')[0].replace(',', '')) for l in lines) if lines else 0
        return ("Latest balances:\n" + "\n".join(lines) + f"\nTotal: {inr(total)}") if lines else "No balances found in the messages yet."

    if re.search(r"\b(biggest|largest|top|highest|most expensive)\b", low):
        n = 5
        m = re.search(r"top (\d+)", low)
        if m: n = int(m.group(1))
        if re.search(r"merchant|payee|where|who", low):
            tot = {}
            for t in spend:
                tot[t["merchant"]] = tot.get(t["merchant"], 0) + signed(t)
            top = sorted(tot.items(), key=lambda kv: -kv[1])[:n]
            return f"Top places you paid in {label}:\n" + "\n".join(f"{i + 1}. {m}: {inr(v)}" for i, (m, v) in enumerate(top))
        if re.search(r"categor", low):
            tot = {}
            for t in spend:
                tot[t["category"]] = tot.get(t["category"], 0) + signed(t)
            top = sorted(tot.items(), key=lambda kv: -kv[1])[:n]
            return f"Biggest spending categories in {label}:\n" + "\n".join(f"{i + 1}. {c}: {inr(v)}" for i, (c, v) in enumerate(top))
        top = sorted(spend, key=lambda t: -t["amount"])[:n]
        return f"Biggest payments in {label}:\n" + "\n".join(f"{t['date']}  {inr(t['amount'])}  {t['merchant']} ({t['category']})" for t in top)

    explicit = bool(re.search(r"last \d+ months?|last month|this month|\ball time\b|\b20\d\d\b", low)) or any(re.search(r"\b" + m + r"[a-z]*\b", low) for m in MONTHS if m != "may")
    if re.search(r"\baverage\b|\bavg\b|per month", low):
        base = pool if explicit else txs
        ms = sorted({t["date"][:7] for t in base})
        use_income = bool(re.search(r"income|earn", low))
        rows = [t for t in base if t["kind"] == ("income" if use_income else "spend")]
        if not ms:
            return "No data for that period."
        return f"Average monthly {'income' if use_income else 'spending'} over {len(ms)} month(s): {inr(sum(signed(t) for t in rows) / len(ms))}."

    if re.search(r"each month|every month|by month|month by month|monthly|month wise|month-wise", low):
        want_income = bool(re.search(r"income|earn|salary", low))
        base = txs if not explicit else pool
        ms = sorted({t["date"][:7] for t in base})
        out = []
        for m in ms:
            r = [t for t in base if t["date"][:7] == m]
            i = sum(signed(t) for t in r if t["kind"] == "income")
            sp = sum(signed(t) for t in r if t["kind"] == "spend")
            iv = sum(signed(t) for t in r if t["kind"] == "invest")
            out.append(f"{MONTH_NAMES[int(m[5:]) - 1][:3]} {m[:4]}: " + (f"income {inr(i)}" if want_income else f"spent {inr(sp)}, income {inr(i)}, invested {inr(iv)}"))
        return "Month by month:\n" + "\n".join(out)

    if re.search(r"\bsave|saving|left over|leftover|remain", low):
        i, s, v = sum(signed(t) for t in income), sum(signed(t) for t in spend), sum(signed(t) for t in invest)
        return f"In {label}: income {inr(i)}, spent {inr(s)}, invested {inr(v)}, left over {inr(i - s - v)}."

    if re.search(r"how many (transactions|payments)|number of", low):
        return f"{len(pool)} transactions in {label}."

    if re.search(r"\bincome|earn|salary|came in|received|credited\b", low) and not re.search(r"spen|spent", low):
        src = {}
        for t in income:
            src[t["merchant"]] = src.get(t["merchant"], 0) + signed(t)
        tot = sum(src.values())
        top = sorted(src.items(), key=lambda kv: -kv[1])[:5]
        return f"Income in {label}: {inr(tot)}.\n" + "\n".join(f"- {m}: {inr(v)}" for m, v in top)

    if re.search(r"\binvest|\bsip\b|mutual", low):
        return f"Invested in {label}: {inr(sum(signed(t) for t in invest))}."

    if re.search(r"spen|spent|expens|cost|paid|pay\b", low) or cat:
        stop = {"spend", "spent", "much", "have", "month", "last", "this", "total", "what", "did", "how", "does", "from", "with",
                "that", "were", "paid", "money", "pay", "payment", "payments", "much", "year", "december", "november", "october"}
        words = [w for w in re.findall(r"[a-z0-9]{4,}", low) if w not in stop and w not in MONTH_NAMES_LOW]
        hit = [t for t in spend if any(w in t["merchant"].lower() for w in words)]
        rows, what = [t for t in spend if (not cat or t["category"] == cat)], (" on " + cat) if cat else ""
        if hit and (not cat or len(hit) < len(rows)):
            rows, what = hit, " on " + ", ".join(sorted({t["merchant"] for t in hit})[:3])
        tot = sum(signed(t) for t in rows)
        extra = ""
        if not what:
            by = {}
            for t in rows:
                by[t["category"]] = by.get(t["category"], 0) + signed(t)
            top = sorted(by.items(), key=lambda kv: -kv[1])[:3]
            extra = "\nBiggest: " + ", ".join(f"{c} {inr(v)}" for c, v in top)
        return f"You spent {inr(tot)}{what} in {label} ({len(rows)} payments).{extra}"

    return ("I can answer things like:\n- How much did I spend in November?\n- How much on food last month?\n"
            "- What is my income each month? / What was my income in December?\n- What are my biggest payments?\n"
            "- Top 5 merchants in October\n- What are my balances?\n- How much did I save in December?\n"
            "- Average monthly spending\nTurn on Claude mode below for open-ended questions.")


# ------------------------------------------------------------ Claude mode
def build_context(txs, include_transactions=False):
    accts = accounts(txs)
    months = sorted({t["date"][:7] for t in txs})
    lines = ["Amounts are INR. Months are YYYY-MM. 'spend' excludes investments and self transfers."]
    seen = set()
    for t in txs:
        k = acct_key(t, accts)
        if k and k not in seen and t.get("balance") is not None:
            seen.add(k); lines.append(f"Latest balance {k}: {round(t['balance'])} on {t['date']}")
    for m in months:
        rows = [t for t in txs if t["date"][:7] == m]
        inc = sum(signed(t) for t in rows if t["kind"] == "income")
        sp = sum(signed(t) for t in rows if t["kind"] == "spend")
        iv = sum(signed(t) for t in rows if t["kind"] == "invest")
        cats = {}
        for t in rows:
            if t["kind"] == "spend":
                cats[t["category"]] = cats.get(t["category"], 0) + signed(t)
        top = ", ".join(f"{c}={round(v)}" for c, v in sorted(cats.items(), key=lambda kv: -kv[1])[:8])
        lines.append(f"{m}: income={round(inc)} spend={round(sp)} invested={round(iv)} | spend by category: {top}")
    if include_transactions:
        lines.append("Recent transactions (date, direction, amount, merchant, category, account):")
        for t in txs[:150]:
            lines.append(f"{t['date']},{t['direction']},{round(t['amount'])},{t['merchant']},{t['category']},{acct_key(t, accts) or t['bank']}")
    return "\n".join(lines)


def answer_claude(question, txs, include_transactions=False):
    key = api_key()
    if not key:
        raise RuntimeError("No API key found. Set ANTHROPIC_API_KEY in the environment that starts Spend Map.")
    system = ("You answer questions about the user's own bank spending using only the data provided. "
              "Be concise and concrete, quote amounts in rupees, and say so when the data cannot answer. "
              "You are not a financial adviser; do not recommend specific investments.")
    body = {"model": MODEL, "max_tokens": 700, "system": system,
            "messages": [{"role": "user", "content": f"DATA\n{build_context(txs, include_transactions)}\n\nQUESTION\n{question}"}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"The AI service refused the request ({e.code}). Check your key and plan.")
    except Exception as e:
        raise RuntimeError(f"Could not reach the AI service: {e}")
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
