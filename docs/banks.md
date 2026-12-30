# Supported banks

32 banks. **Verified** means the layouts were checked against real messages. **Template** means the wording comes from publicly documented SMS formats and has not been verified. If a template is wrong for you, please [open a bank issue](../../../issues/new?template=bank-request.md) with a redacted example (digits blanked, names replaced).

| Bank | Status | SMS sender ids | Sample layouts |
|---|---|---|---|
| DBS Bank India | Verified | DBSBNK, DBS | 2 |
| Punjab National Bank | Verified | PNBSMS, PNBBNK, PUNJAB | 2 |
| HDFC Bank | Template | HDFCBK, HDFCBN | 2 |
| ICICI Bank | Template | ICICIB, ICICIT, ICICI | 2 |
| State Bank of India | Template | SBIUPI, SBIINB, SBIPSG, SBICRD, CBSSBI | 2 |
| Axis Bank | Template | AXISBK, AXISBN | 2 |
| Kotak Mahindra Bank | Template | KOTAKB, KMBL | 2 |
| Bank of Baroda | Template | BOBSMS, BOBTXN, BARODA | 2 |
| Canara Bank | Template | CANBNK, CANARA | 2 |
| IDFC FIRST Bank | Template | IDFCFB, IDFCBK | 1 |
| YES Bank | Template | YESBNK, YESBK | 1 |
| IndusInd Bank | Template | INDUSB, IBLBNK | 1 |
| Federal Bank | Template | FEDBNK, FEDFIB | 1 |
| AU Small Finance Bank | Template | AUBANK, AUSFBL | 1 |
| Union Bank of India | Template | UNIONB, UBOI | 1 |
| Bank of India | Template | BOIIND, BOISMS | 1 |
| Indian Bank | Template | INDBNK, INDIAN | 1 |
| Indian Overseas Bank | Template | IOBCHN, IOBBNK | 1 |
| UCO Bank | Template | UCOBNK, UCOBK | 1 |
| Central Bank of India | Template | CBOIND, CENTBK | 1 |
| RBL Bank | Template | RBLBNK, RBLCRD | 1 |
| Paytm Payments Bank | Template | PAYTMB, PYTMPB | 1 |
| Standard Chartered | Template | SCBANK, STCHRD | 1 |
| HSBC India | Template | HSBCIN, HSBC | 1 |
| Bandhan Bank | Template | BANDHN, BDNBNK | 1 |
| IDBI Bank | Template | IDBIBK, IDBIBN | 1 |
| Karur Vysya Bank | Template | KVBANK, KVBSMS | 1 |
| South Indian Bank | Template | SIBSMS, SOUTHI | 1 |
| Karnataka Bank | Template | KARBNK, KTKBNK | 1 |
| Tamilnad Mercantile Bank | Template | TMBANK, TMBSMS | 1 |
| Equitas Small Finance Bank | Template | EQUTAS, EQSFBL | 1 |
| Ujjivan Small Finance Bank | Template | UJJIVN, UJVSFB | 1 |

Sender ids are the short names that appear as the SMS header, for example `VM-HDFCBK-S`. They vary by region and over time, which is why Spend Map also recognises the bank from the wording of the message.

Add your bank: edit `banks.py`, add one entry with two made-up sample messages, and run `python3 -I tests/test_sms_parser.py`. See [CONTRIBUTING.md](../CONTRIBUTING.md).
