"""Bank registry. One entry per bank.

To add a bank:
  1. Add a dict below with its `senders` (SMS header ids), `names` (text that appears in the SMS body)
     and one or two made-up `samples` in that bank's wording.
  2. Run `python3 -I tests/test_sms_parser.py`. Every sample is checked automatically.

`verified: True` means the layouts were checked against real messages. Everything else is a template
written from publicly documented SMS wording and has NOT been verified. If a template is wrong for you,
please open an issue with a redacted example (digits blanked, names replaced).

Samples are synthetic: fake amounts, fake names, fake account endings.
"""

# sample = (text, direction, amount)
BANKS = [
    {"id": "DBS", "name": "DBS Bank India", "verified": True,
     "senders": ["DBSBNK", "DBS"], "names": [r"\bteam dbs\b", r"\bdbs bank\b"],
     "layouts": [r"your account no\.? x+\d+ (?:is )?(?:debited|credited)", r"current balance is inr"],
     "samples": [
         ("Dear Customer, Your account no XXXXXXXX1111 is debited with INR 40.00 on 30-Dec-2026. Current Balance is INR1000.58.", "debit", 40.0),
         ("We have transferred Rs. 1500.00 from your account ending with XXXXXXXX1111 to pay EXAMPLECARD bill. Team DBS", "debit", 1500.0)]},
    {"id": "PNB", "name": "Punjab National Bank", "verified": True,
     "senders": ["PNBSMS", "PNBBNK", "PUNJAB"], "names": [r"-\s*pnb\b", r"\bpunjab national\b"],
     "layouts": [r"fwd this sms to \d+ to block upi", r"a/c x+\d+ (?:debited|credited) inr"],
     "samples": [
         ("A/c X2222 debited INR 70.00 Dt 30-12-26 18:16:42 to Test Person thru UPI:111222333444.Bal INR 2000.89 Not u?Fwd this SMS to 9000000000 to block UPI.-PNB", "debit", 70.0),
         ("A/c XX1234 debited by Rs.500.00 on 29-12-2026 trf to RAHUL SHARMA Refno 123456789012. Avl Bal Rs.12,345.67. If not you, call 1800-180-2222 -PNB", "debit", 500.0)]},
    {"id": "HDFC", "name": "HDFC Bank", "verified": False,
     "senders": ["HDFCBK", "HDFCBN"], "names": [r"\bhdfc bank\b"], "layouts": [],
     "samples": [
         ("Sent Rs.500.00 from HDFC Bank A/c *1234 on 30-12-26 to EXAMPLE SHOP (UPI Ref No 123456789012). Not you? Call 18002586161", "debit", 500.0),
         ("HDFC Bank: Rs 25000.00 credited to a/c XX1234 on 30-12-26 by VPA friend@ybl (UPI Ref No 123456789012).", "credit", 25000.0)]},
    {"id": "ICICI", "name": "ICICI Bank", "verified": False,
     "senders": ["ICICIB", "ICICIT", "ICICI"], "names": [r"\bicici bank\b"], "layouts": [],
     "samples": [
         ("ICICI Bank Acct XX123 debited for Rs 500.00 on 30-Dec-26; EXAMPLE SHOP credited. UPI:123456789012. Call 18002662 for dispute.", "debit", 500.0),
         ("ICICI Bank Acct XX123 credited with Rs 25,000.00 on 30-Dec-26 from SOMEONE. UPI:123456789012.", "credit", 25000.0)]},
    {"id": "SBI", "name": "State Bank of India", "verified": False,
     "senders": ["SBIUPI", "SBIINB", "SBIPSG", "SBICRD", "CBSSBI"], "names": [r"-\s*sbi\b", r"\bstate bank of india\b"], "layouts": [],
     "samples": [
         ("Dear UPI user A/C X1234 debited by 500.0 on date 30Dec26 trf to EXAMPLE SHOP Refno 123456789012. If not u? call 1800111109-SBI", "debit", 500.0),
         ("Your A/C XXXXX781234 Credited INR 25,000.00 on 30/12/26 -Deposit by transfer from SOMEONE. Avl Bal INR 30,000.00-SBI", "credit", 25000.0)]},
    {"id": "AXIS", "name": "Axis Bank", "verified": False,
     "senders": ["AXISBK", "AXISBN"], "names": [r"\baxis bank\b"], "layouts": [],
     "samples": [
         ("INR 500.00 debited A/c no. XX1234 30-12-26, 10:15:00 UPI/P2M/123456789012/EXAMPLE SHOP Not you? SMS BLOCK UPI to 18001035577 -Axis Bank", "debit", 500.0),
         ("INR 25000.00 credited to A/c no. XX1234 on 30-12-26 10:15:00 UPI/P2A/123456789012/SOMEONE. -Axis Bank", "credit", 25000.0)]},
    {"id": "KOTAK", "name": "Kotak Mahindra Bank", "verified": False,
     "senders": ["KOTAKB", "KMBL"], "names": [r"\bkotak\b"], "layouts": [],
     "samples": [
         ("Sent Rs.500.00 from Kotak Bank AC X1234 to shop@okhdfc on 30-12-26.UPI Ref 123456789012.", "debit", 500.0),
         ("Received Rs.25000.00 in your Kotak Bank AC X1234 from friend@ybl on 30-12-26.UPI Ref 123456789012.", "credit", 25000.0)]},
    {"id": "BOB", "name": "Bank of Baroda", "verified": False,
     "senders": ["BOBSMS", "BOBTXN", "BARODA"], "names": [r"\bbank of baroda\b", r"-\s*bob\b"], "layouts": [],
     "samples": [
         ("Rs.500.00 Dr. from A/C XXXXXX1234 and Cr. to shop@upi. Ref:123456789012. AvlBal:Rs30000.00(2026:12:30 10:15:00)-Bank of Baroda", "debit", 500.0),
         ("Rs.25000.00 Credited to your A/C XXXXXX1234 on 30-12-26 by UPI ref 123456789012. AvlBal:Rs55000.00-Bank of Baroda", "credit", 25000.0)]},
    {"id": "CANARA", "name": "Canara Bank", "verified": False,
     "senders": ["CANBNK", "CANARA"], "names": [r"\bcanara bank\b"], "layouts": [],
     "samples": [
         ("An amount of INR 500.00 has been DEBITED to your account XXX1234 on 30/12/2026 Total Avail.bal INR 30,000.00 - Canara Bank", "debit", 500.0),
         ("An amount of INR 25,000.00 has been CREDITED to your account XXX1234 on 30/12/2026 Total Avail.bal INR 55,000.00 - Canara Bank", "credit", 25000.0)]},
    {"id": "IDFC", "name": "IDFC FIRST Bank", "verified": False,
     "senders": ["IDFCFB", "IDFCBK"], "names": [r"\bidfc first\b"], "layouts": [],
     "samples": [
         ("Your A/C XX1234 has been debited with INR 500.00 on 30-12-2026 towards UPI/123456789012/EXAMPLE SHOP. Bal: INR 30,000.00 -IDFC FIRST Bank", "debit", 500.0)]},
    {"id": "YES", "name": "YES Bank", "verified": False,
     "senders": ["YESBNK", "YESBK"], "names": [r"\byes bank\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from A/c XX1234 on 30-12-26 to VPA shop@ybl. UPI Ref 123456789012. Bal Rs.30000.00 -YES BANK", "debit", 500.0)]},
    {"id": "INDUSIND", "name": "IndusInd Bank", "verified": False,
     "senders": ["INDUSB", "IBLBNK"], "names": [r"\bindusind\b"], "layouts": [],
     "samples": [("INR 500.00 debited from A/c XX1234 on 30-12-26 at EXAMPLE STORE. Avl Bal INR 30,000.00-IndusInd Bank", "debit", 500.0)]},
    {"id": "FEDERAL", "name": "Federal Bank", "verified": False,
     "senders": ["FEDBNK", "FEDFIB"], "names": [r"\bfederal bank\b"], "layouts": [],
     "samples": [("Rs 500.00 debited from your A/c XX1234 on 30-12-2026 10:15:00 via UPI to EXAMPLE SHOP. Ref no 123456789012. -Federal Bank", "debit", 500.0)]},
    {"id": "AU", "name": "AU Small Finance Bank", "verified": False,
     "senders": ["AUBANK", "AUSFBL"], "names": [r"\bau (?:small finance )?bank\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your AU Bank A/c XX1234 on 30-12-26 to shop@upi. Ref 123456789012. Bal Rs.30000.00", "debit", 500.0)]},
    {"id": "UNION", "name": "Union Bank of India", "verified": False,
     "senders": ["UNIONB", "UBOI"], "names": [r"\bunion bank\b"], "layouts": [],
     "samples": [("A/c *1234 Debited for Rs:500.00 on 30-12-2026 10:15:00 by Mob Bk ref no 123456789012 Avl Bal Rs:30000.00.If not you, Call 1800222243 -Union Bank of India", "debit", 500.0)]},
    {"id": "BOI", "name": "Bank of India", "verified": False,
     "senders": ["BOIIND", "BOISMS"], "names": [r"(?<!central )(?<!state )(?<!union )\bbank of india\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your Bank of India A/c XX1234 on 30-12-26. UPI Ref 123456789012. Avl Bal Rs 30000.00 -BOI", "debit", 500.0)]},
    {"id": "INDIANBANK", "name": "Indian Bank", "verified": False,
     "senders": ["INDBNK", "INDIAN"], "names": [r"\bindian bank\b"], "layouts": [],
     "samples": [("Your a/c no. XXXXXX1234 is debited for Rs.500.00 on 30-12-26 and credited to a/c no. XXXXXX9876 (UPI Ref no 123456789012).-Indian Bank", "debit", 500.0)]},
    {"id": "IOB", "name": "Indian Overseas Bank", "verified": False,
     "senders": ["IOBCHN", "IOBBNK"], "names": [r"\bindian overseas\b", r"-\s*iob\b"], "layouts": [],
     "samples": [("Your a/c XXXXX1234 debited Rs.500.00 on 30-12-26 for UPI Ref 123456789012. Avl bal Rs.30000.00 -IOB", "debit", 500.0)]},
    {"id": "UCO", "name": "UCO Bank", "verified": False,
     "senders": ["UCOBNK", "UCOBK"], "names": [r"\buco bank\b"], "layouts": [],
     "samples": [("A/c XX1234 debited by Rs.500.00 on 30-12-26 (UPI Ref 123456789012). Avl bal Rs.30000.00 -UCO Bank", "debit", 500.0)]},
    {"id": "CBI", "name": "Central Bank of India", "verified": False,
     "senders": ["CBOIND", "CENTBK"], "names": [r"\bcentral bank of india\b"], "layouts": [],
     "samples": [("Your a/c XX1234 debited Rs.500.00 on 30-12-26 (UPI Ref 123456789012). Avl Bal Rs.30000.00 -Central Bank of India", "debit", 500.0)]},
    {"id": "RBL", "name": "RBL Bank", "verified": False,
     "senders": ["RBLBNK", "RBLCRD"], "names": [r"\brbl bank\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your RBL Bank A/c XX1234 on 30-12-26 (UPI Ref 123456789012).", "debit", 500.0)]},
    {"id": "PAYTM", "name": "Paytm Payments Bank", "verified": False,
     "senders": ["PAYTMB", "PYTMPB"], "names": [r"\bpaytm payments bank\b"], "layouts": [],
     "samples": [("Rs 500.00 debited from your Paytm Payments Bank A/c XX1234 on 30-12-26 for UPI Ref 123456789012.", "debit", 500.0)]},
    {"id": "SCB", "name": "Standard Chartered", "verified": False,
     "senders": ["SCBANK", "STCHRD"], "names": [r"\bstandard chartered\b", r"\bsc bank\b"], "layouts": [],
     "samples": [("Your SC Bank A/c XX1234 debited INR 500.00 on 30-12-26 at EXAMPLE STORE. Avl Bal INR 30,000.00", "debit", 500.0)]},
    {"id": "HSBC", "name": "HSBC India", "verified": False,
     "senders": ["HSBCIN", "HSBC"], "names": [r"\bhsbc\b"], "layouts": [],
     "samples": [("INR 500.00 has been debited from your HSBC A/c XX1234 on 30-12-26 for UPI Ref 123456789012.", "debit", 500.0)]},
    {"id": "BANDHAN", "name": "Bandhan Bank", "verified": False,
     "senders": ["BANDHN", "BDNBNK"], "names": [r"\bbandhan bank\b"], "layouts": [],
     "samples": [("Rs 500.00 debited from your Bandhan Bank A/c XX1234 on 30-12-26 (UPI Ref 123456789012). Bal Rs 30000.00", "debit", 500.0)]},
    {"id": "IDBI", "name": "IDBI Bank", "verified": False,
     "senders": ["IDBIBK", "IDBIBN"], "names": [r"\bidbi bank\b"], "layouts": [],
     "samples": [("Your A/c XX1234 is debited by Rs.500.00 on 30-12-26 (UPI Ref 123456789012). Bal Rs.30000.00 -IDBI Bank", "debit", 500.0)]},
    {"id": "KVB", "name": "Karur Vysya Bank", "verified": False,
     "senders": ["KVBANK", "KVBSMS"], "names": [r"\bkarur vysya\b", r"\bkvb\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your KVB A/c XX1234 on 30-12-26 (UPI Ref 123456789012). Bal Rs.30000.00", "debit", 500.0)]},
    {"id": "SIB", "name": "South Indian Bank", "verified": False,
     "senders": ["SIBSMS", "SOUTHI"], "names": [r"\bsouth indian bank\b", r"\bsib\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your SIB A/c XX1234 on 30-12-26 via UPI Ref 123456789012. Avl Bal Rs.30000.00", "debit", 500.0)]},
    {"id": "KARNATAKA", "name": "Karnataka Bank", "verified": False,
     "senders": ["KARBNK", "KTKBNK"], "names": [r"\bkarnataka bank\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your Karnataka Bank A/c XX1234 on 30-12-26 (UPI Ref 123456789012).", "debit", 500.0)]},
    {"id": "TMB", "name": "Tamilnad Mercantile Bank", "verified": False,
     "senders": ["TMBANK", "TMBSMS"], "names": [r"\btamilnad mercantile\b", r"\btmb\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your TMB A/c XX1234 on 30-12-26 (UPI Ref 123456789012). Bal Rs.30000.00", "debit", 500.0)]},
    {"id": "EQUITAS", "name": "Equitas Small Finance Bank", "verified": False,
     "senders": ["EQUTAS", "EQSFBL"], "names": [r"\bequitas\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your Equitas A/c XX1234 on 30-12-26 (UPI Ref 123456789012).", "debit", 500.0)]},
    {"id": "UJJIVAN", "name": "Ujjivan Small Finance Bank", "verified": False,
     "senders": ["UJJIVN", "UJVSFB"], "names": [r"\bujjivan\b"], "layouts": [],
     "samples": [("Rs.500.00 debited from your Ujjivan A/c XX1234 on 30-12-26 (UPI Ref 123456789012).", "debit", 500.0)]},
]

SENDER_INDEX = {}
for _b in BANKS:
    for _s in _b["senders"]:
        SENDER_INDEX[_s.upper()] = _b["id"]
