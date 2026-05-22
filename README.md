# Budget Tracker Bot — Complete Setup Guide

Always-on cloud budget tracker. Runs on Railway (free).
Reads your bank SMS, tracks spending, alerts you on Telegram.

---

## What you need (all free)

| What         | Where to get it           |
|--------------|---------------------------|
| Telegram bot | t.me/BotFather            |
| Anthropic key| console.anthropic.com     |
| Supabase DB  | supabase.com              |
| Railway host | railway.app               |
| GitHub repo  | github.com                |
| Android app  | SMS Forwarder (Play Store)|

---

## Step 1 — Create Telegram bot (3 min)

1. Open Telegram → search @BotFather → send /newbot
2. Give it a name e.g. "My Spending Bot"
3. Give it a username e.g. "myspending2026bot"
4. Copy the token:  7123456789:AAFxxx...
5. Message @userinfobot → copy your numeric Chat ID

---

## Step 2 — Create Supabase database (5 min)

1. Go to supabase.com → Sign up free
2. New project → choose a region close to India (Singapore)
3. Wait 2 minutes for it to start
4. Go to Settings → Database → copy the "Connection string (URI)"
   Looks like: postgresql://postgres:PASSWORD@db.xxx.supabase.co:5432/postgres

---

## Step 3 — Push code to GitHub (5 min)

1. Go to github.com → New repository → name it "spending-bot" → Public
2. Upload all these files:
   - main.py
   - bot.py
   - config.py
   - parser.py
   - db.py
   - reports.py
   - requirements.txt
   - Procfile
3. Click "Commit changes"

---

## Step 4 — Deploy on Railway (5 min)

1. Go to railway.app → Sign up with GitHub
2. New Project → Deploy from GitHub repo → select "spending-bot"
3. Railway will start building automatically
4. Go to your project → Variables tab → Add these one by one:

```
TELEGRAM_BOT_TOKEN    = 7123456789:AAFxxx...
TELEGRAM_CHAT_ID      = 123456789
ANTHROPIC_API_KEY     = sk-ant-xxx...
DATABASE_URL          = postgresql://postgres:...@db.xxx.supabase.co:5432/postgres
```

5. Go to Settings → Generate Domain
   Your URL will be: https://spending-bot-xxx.railway.app

---

## Step 5 — Set your monthly budgets (2 min)

Edit config.py line 20-32 before uploading to GitHub:

```python
MONTHLY_BUDGETS = {
    "food":          5000,    # change to your limit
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
```

---

## Step 6 — Install SMS Forwarder on Android (3 min)

1. Play Store → search "SMS Forwarder" by Bogdan Balaban → Install
2. Open app → tap "+" → New Rule
3. Sender filter: type your bank names (HDFCBK, ICICIB, AXISBK etc.)
4. Action: HTTP POST
5. URL: https://your-app.railway.app/sms
6. Body template (JSON):
```json
{"from": "%from%", "body": "%body%", "date": "%date%"}
```
7. Save → tap the rule → Test it

---

## Step 7 — Test the bot (1 min)

Open Telegram → find your bot → send:
  /start

You should see the welcome message. Now send a test:
  /ask how much have I spent today

---

## Telegram commands

| Command   | What it does                          |
|-----------|---------------------------------------|
| /today    | Show today's transactions             |
| /month    | Full monthly summary with budget bars |
| /budget   | Budget status for all categories      |
| /ask ...  | Ask anything in plain English         |
| /pending  | Show unclassified transactions        |
| /start    | Show help                             |

---

## What you will receive automatically

**Every bank transaction:**
```
🍔 New transaction
   ₹549 at Swiggy
   Card: HDFC xx4521
   Category: Food

   Food budget this month
   ▓▓▓▓▓▓░░░░  64%
   ₹3,200 of ₹5,000
```

**Unknown merchant:**
```
❓ Unknown transaction — help me categorize it
   Amount: ₹1,200
   SMS: POS 4521*XRTYL9 debited...

   [🍔 Food] [🛒 Groceries] [✈️ Travel]
   [🛍️ Shopping] [💡 Utilities] [💊 Health]
```

**Every evening 9 PM:**
```
📊 Monthly spending report — May 2026

Total: ₹18,400 of ₹47,000  (39%)

🍔 Food
   ▓▓▓▓▓▓░░  78%  — ₹3,900 / ₹5,000  (12 txns) 🟡
🛒 Groceries
   ▓▓▓░░░░░  42%  — ₹1,680 / ₹4,000  (5 txns)
...
```

---

## Troubleshooting

**Bot not responding:**
- Check Railway logs (Deployments tab → View Logs)
- Make sure all 4 environment variables are set correctly

**SMS not being received:**
- Open SMS Forwarder → test your rule manually
- Check the URL is exactly: https://your-app.railway.app/sms

**Database error:**
- Make sure DATABASE_URL starts with postgresql:// not postgres://
  (Railway sometimes gives postgres:// — change to postgresql://)

---

## Cost

Everything is free within these limits:
- Railway free tier: 500 hours/month (enough for 24/7)
- Supabase free tier: 500MB storage, 50,000 rows (years of data)
- Anthropic API: ~₹1-2 per day for categorization
- Telegram: free forever
