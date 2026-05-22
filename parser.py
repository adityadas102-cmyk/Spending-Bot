"""
============================================================
  parser.py  —  Indian bank SMS transaction parser
  Handles HDFC, SBI, ICICI, Axis, Kotak, IDFC, Yes Bank,
  IndusInd, RBL, AU Bank, Amex, Citi, SC
============================================================
"""

import re
from datetime import datetime
from typing import Optional
from config import CATEGORY_RULES, BANK_SMS_SENDERS

# ── Regex patterns for different Indian bank SMS formats ────────────────────
SMS_PATTERNS = [
    # HDFC: Rs.1,234.56 debited from a/c **1234 to SWIGGY on 12-05-26
    re.compile(
        r"(?:Rs\.?|INR|₹)\s*([0-9,]+\.?\d*)\s+"
        r"(?:debited|spent|used|deducted)\b.*?"
        r"(?:to|at|on)\s+([A-Z0-9][A-Z0-9 @.*&\-/]{2,40}?)\s+"
        r"on\s+(\d{1,2}[-/]\d{2}[-/]\d{2,4})",
        re.IGNORECASE | re.DOTALL
    ),
    # ICICI: INR 500.00 spent on CC XX1234 at Amazon.in on 2026-05-12
    re.compile(
        r"(?:Rs\.?|INR|₹)\s*([0-9,]+\.?\d*)\s+"
        r"(?:spent|debited|used)\b.*?"
        r"(?:at|to)\s+([A-Z0-9][A-Z0-9 @.*&\-/]{2,40}?)\s+"
        r"on\s+(\d{4}-\d{2}-\d{2}|\d{1,2}[-/]\d{2}[-/]\d{2,4})",
        re.IGNORECASE | re.DOTALL
    ),
    # SBI: Your A/c XX1234 is debited for Rs.2500 at IRCTC on 12May26
    re.compile(
        r"(?:Rs\.?|INR|₹)\s*([0-9,]+\.?\d*)\s+"
        r"(?:at|to)\s+([A-Z0-9][A-Z0-9 @.*&\-/]{2,40}?)\s+"
        r"on\s+(\d{1,2}\s*\w{3}\s*\d{2,4}|\d{1,2}[-/]\d{2}[-/]\d{2,4})",
        re.IGNORECASE | re.DOTALL
    ),
    # Axis: INR 1200.00 debited from Axis Bank A/C XX4521 for Amazon 12-05-2026
    re.compile(
        r"(?:Rs\.?|INR|₹)\s*([0-9,]+\.?\d*)\s+"
        r"debited\b.*?(?:for|to|at)\s+([A-Z0-9][A-Z0-9 @.*&\-/]{2,40}?)\s+"
        r"(\d{1,2}[-/]\d{2}[-/]\d{2,4})",
        re.IGNORECASE | re.DOTALL
    ),
    # Generic: any debit with amount
    re.compile(
        r"(?:Rs\.?|INR|₹)\s*([0-9,]+\.?\d*)\s+(?:debited|paid|spent)",
        re.IGNORECASE
    ),
]

CARD_PATTERN = re.compile(r"(?:[Xx*]{2,}|ending\s+(?:with\s+)?)(\d{4})", re.IGNORECASE)

BANK_MAP = {
    "HDFCBK": "HDFC Bank",  "HDFCCC": "HDFC Bank",
    "SBICRD": "SBI",         "SBIINB": "SBI",        "SBIPSG": "SBI",
    "ICICIB": "ICICI Bank",  "ICICIT": "ICICI Bank",
    "AXISBK": "Axis Bank",   "AXISCC": "Axis Bank",
    "KOTAKB": "Kotak Bank",  "KOTAK":  "Kotak Bank",
    "IDFCBK": "IDFC First",  "IDFCCC": "IDFC First",
    "YESBNK": "Yes Bank",    "YESCC":  "Yes Bank",
    "INDBNK": "IndusInd",    "INDUSL": "IndusInd",
    "RBLBNK": "RBL Bank",    "RBLCRD": "RBL Bank",
    "AUBANK": "AU Bank",     "AUSMFB": "AU Bank",
    "AMEXIN": "Amex",
    "CITIBN": "Citi Bank",
    "SCBNKI": "Standard Chartered",
}


def detect_category(merchant: str) -> str:
    ml = merchant.lower()
    for cat, keywords in CATEGORY_RULES.items():
        if any(kw in ml for kw in keywords):
            return cat
    return "unknown"


def normalise_date(raw: str) -> str:
    raw = raw.strip()
    for fmt in (
        "%d-%m-%y", "%d/%m/%y", "%d-%m-%Y", "%d/%m/%Y",
        "%Y-%m-%d", "%d%b%y", "%d%b%Y", "%d %b %y", "%d %b %Y",
        "%d %B %Y", "%d %B %y",
    ):
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return datetime.now().strftime("%Y-%m-%d")


def clean_merchant(raw: str) -> str:
    """Remove noise from merchant names."""
    # Remove trailing card/ref numbers
    raw = re.sub(r"\s+\d{6,}$", "", raw.strip())
    raw = re.sub(r"\s+[A-Z]{2}\d{6,}$", "", raw)
    # Title-case
    return raw.strip().title()


def parse_sms_text(text: str, sender: str = "") -> Optional[dict]:
    """Parse a bank SMS and return a transaction dict, or None."""
    amount, merchant, txn_date = None, "Unknown", None

    for pattern in SMS_PATTERNS:
        m = pattern.search(text)
        if m:
            groups = m.groups()
            if len(groups) >= 1 and groups[0]:
                try:
                    amount = float(groups[0].replace(",", ""))
                except ValueError:
                    continue
            if len(groups) >= 2 and groups[1]:
                merchant = clean_merchant(groups[1])
            if len(groups) >= 3 and groups[2]:
                txn_date = normalise_date(groups[2])
            break

    if amount is None or amount <= 0:
        return None

    # Skip if it looks like a credit (not a debit)
    credit_keywords = ["credited", "received", "refund", "cashback", "reward"]
    if any(k in text.lower() for k in credit_keywords):
        return None

    if not txn_date:
        txn_date = datetime.now().strftime("%Y-%m-%d")

    # Card number
    card_m = CARD_PATTERN.search(text)
    card   = f"xx{card_m.group(1)}" if card_m else "unknown"

    # Bank name
    bank = "Unknown Bank"
    sender_up = sender.upper().replace("-", "").replace(" ", "")
    for key, name in BANK_MAP.items():
        if key in sender_up:
            bank = name
            break

    category = detect_category(merchant)

    return {
        "date":     txn_date,
        "amount":   amount,
        "merchant": merchant,
        "category": category,
        "card":     card,
        "bank":     bank,
        "source":   "sms",
        "raw_text": text[:300],
    }
