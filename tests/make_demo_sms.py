"""Generate SYNTHETIC bank SMS (fake) for testing the dashboard. Not real data."""
import random, datetime as dt, sys
random.seed(7)
out = []
bal = {"DBS": 60000.0, "PNB": 200000.0}
acct = {"DBS": "5678", "PNB": "1234"}
sender = {"DBS": "AX-DBSBNK", "PNB": "VM-PNBSMS"}

def sms(bank, day, direction, amt, who, ref=None):
    bal[bank] += amt if direction == "credit" else -amt
    ref = ref or str(random.randint(10**11, 10**12 - 1))
    d = day.strftime("%d-%b-%y")
    if bank == "DBS":
        if direction == "debit":
            t = f"Your a/c XX{acct[bank]} is debited by INR {amt:,.2f} on {d}. Info: UPI/DR/{ref}/{who}/okicici/Payment. Avl Bal: INR {bal[bank]:,.2f}"
        else:
            t = f"INR {amt:,.2f} credited to your DBS a/c XX{acct[bank]} on {d} by NEFT from {who}. Available balance INR {bal[bank]:,.2f}"
    else:
        dd = day.strftime("%d-%m-%Y")
        if direction == "debit":
            t = f"A/c XX{acct[bank]} debited by Rs.{amt:,.2f} on {dd} trf to {who} Refno {ref}. Avl Bal Rs.{bal[bank]:,.2f}. If not you, call 1800-180-2222 -PNB"
        else:
            t = f"Dear Customer, A/c XXXXXX{acct[bank]} credited with Rs.{amt:,.2f} on {dd} from {who} UPI Ref {ref}. Bal Rs.{bal[bank]:,.2f} -PNB"
    out.append((day, f"#SMS#\nSender: {sender[bank]}\nDate: {day.isoformat()}T{random.randint(8,22):02d}:{random.randint(0,59):02d}:00+05:30\n{t}"))

merchants = [("SWIGGY", 180, 650), ("ZOMATO", 200, 700), ("BLINKIT", 150, 900), ("ZEPTO", 120, 600), ("UBER", 90, 400),
             ("RAPIDO", 40, 160), ("AMAZON PAY", 300, 2500), ("CAFE COFFEE DAY", 150, 400), ("IRCTC", 400, 1800)]
for mi, (y, m) in enumerate([(2026, 10), (2026, 11), (2026, 12)]):
    first = dt.date(y, m, 1)
    sms("DBS", first, "credit", 117000.0, "ACME PAYROLL")
    sms("DBS", first, "debit", 6000.0, "EXAMPLE FUND SIP A")
    sms("DBS", dt.date(y, m, 5), "debit", 13000.0, "EXAMPLE FUND SIP B")
    sms("DBS", dt.date(y, m, 3), "debit", 10000.0, "SELF PNB")
    sms("PNB", dt.date(y, m, 3), "credit", 10000.0, "SELF DBS")
    sms("PNB", dt.date(y, m, 4), "debit", 20000.0, "A SHARMA")
    sms("DBS", dt.date(y, m, 8), "debit", 1100.0 + 300 * mi, "BESCOM ELECTRICITY")
    sms("DBS", dt.date(y, m, 7), "debit", 10000.0 + 2500 * mi, "ICICI CREDIT CARD")
    sms("DBS", dt.date(y, m, 12), "debit", 2399.0, "CLAUDE ANTHROPIC")
    sms("PNB", dt.date(y, m, 15), "debit", 2000.0, "ATM CASH WDL")
    for _ in range(26):
        name, lo, hi = random.choice(merchants)
        day = dt.date(y, m, random.randint(1, 28))
        sms(random.choice(["DBS", "DBS", "PNB"]), day, "debit", float(random.randint(lo, hi)), name)
out.sort(key=lambda x: x[0])
sys.stdout.write("\n".join(b for _, b in out) + "\n")
