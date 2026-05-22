"""
============================================================
  config.py  —  All settings in one place
  Edit MONTHLY_BUDGETS to set your limits per category.
============================================================
"""

import os

# ── API keys & tokens (set these in Railway environment variables) ──────────
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID   = int(os.environ["TELEGRAM_CHAT_ID"])
ANTHROPIC_API_KEY  = os.environ["ANTHROPIC_API_KEY"]
DATABASE_URL       = os.environ["DATABASE_URL"]

# ── Your monthly budget limits in ₹ ─────────────────────────────────────────
# Edit these to match your personal limits
MONTHLY_BUDGETS = {
    "food":          5000,
    "groceries":     4000,
    "travel":        8000,
    "shopping":      6000,
    "utilities":     3000,
    "health":        3000,
    "entertainment": 2000,
    "fuel":          3000,
    "finance":      10000,
    "other":         3000,
}

# ── Bank SMS sender IDs — add yours if missing ──────────────────────────────
BANK_SMS_SENDERS = [
    "HDFCBK", "HDFCCC",
    "SBICRD", "SBIINB", "SBIPSG",
    "ICICIB", "ICICIT",
    "AXISBK", "AXISCC",
    "KOTAKB", "KOTAK",
    "IDFCBK", "IDFCCC",
    "YESBNK", "YESCC",
    "INDBNK", "INDUSL",
    "RBLBNK", "RBLCRD",
    "AUBANK", "AUSMFB",
    "AMEXIN", "CITIBN", "SCBNKI",
]

# ── Merchant → category mapping (extend as needed) ──────────────────────────
CATEGORY_RULES = {
    "food": [
        "swiggy","zomato","uber eats","dominos","pizza","mcdonald","kfc",
        "subway","starbucks","cafe","restaurant","food","bake","dunkin",
        "burger","biryani","haldiram","barbeque","costa coffee","chaayos",
    ],
    "groceries": [
        "bigbasket","blinkit","zepto","grofers","jiomart","reliance fresh",
        "more supermarket","dmart","nature's basket","milk","grocery","supermarket",
    ],
    "travel": [
        "makemytrip","goibibo","irctc","ixigo","cleartrip","oyo","uber",
        "ola","rapido","meru","taxi","railway","airlines","indigo","spicejet",
        "air india","vistara","akasa","bus","metro","redbus","yatra",
    ],
    "shopping": [
        "amazon","flipkart","myntra","ajio","nykaa","meesho","snapdeal",
        "tata cliq","reliance digital","croma","vijay sales","ikea",
        "pepperfry","urban ladder","decathlon",
    ],
    "utilities": [
        "electricity","bescom","tata power","adani","msedcl","bsnl","airtel",
        "jio","vodafone","vi ","act fibernet","broadband","internet","gas",
        "indane","bharat gas","hp gas","water","bwssb",
    ],
    "health": [
        "pharmacy","apollo","medplus","1mg","netmeds","pharmeasy","hospital",
        "clinic","doctor","diagnostic","thyrocare","lal path","healthkart",
    ],
    "entertainment": [
        "netflix","amazon prime","hotstar","disney","zee5","sonyliv",
        "spotify","gaana","wynk","bookmyshow","pvr","inox","cinepolis","steam",
    ],
    "fuel": [
        "petrol","diesel","fuel","iocl","hpcl","bpcl","indian oil",
        "hp petrol","shell","reliance petrol",
    ],
    "finance": [
        "emi","loan","insurance","lic","premium","mutual fund","sip",
        "zerodha","groww","upstox","hdfc life","icici pru","bajaj",
    ],
}

# ── Daily report time (24-hour, IST) ────────────────────────────────────────
DAILY_REPORT_HOUR   = 21   # 9 PM
DAILY_REPORT_MINUTE = 0
