"""
============================================================
  main.py  —  Entry point for Railway deployment
  Runs three things together:
    1. Flask web server  (receives SMS webhooks)
    2. Telegram bot      (polling for your messages)
    3. Daily scheduler   (9 PM report every evening)
============================================================

HOW TO RUN LOCALLY FOR TESTING:
  python main.py

HOW TO DEPLOY ON RAILWAY:
  1. Push this folder to a GitHub repo
  2. Connect repo to Railway → it auto-deploys
  3. Set environment variables in Railway dashboard
  4. Your webhook URL will be: https://yourapp.railway.app/sms
"""

import threading
import asyncio
import logging
import time
from datetime import datetime

from flask import Flask
from bot import flask_app, build_telegram_app, send_daily_report
from db import init_db
from config import DAILY_REPORT_HOUR, DAILY_REPORT_MINUTE

log = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────
#  DAILY SCHEDULER  —  sends report at 9 PM IST every day
# ─────────────────────────────────────────────────────────

def scheduler_loop():
    """Runs in a background thread, fires daily report at configured time."""
    last_sent_date = None
    while True:
        now = datetime.now()
        if (now.hour == DAILY_REPORT_HOUR and
                now.minute == DAILY_REPORT_MINUTE and
                last_sent_date != now.date()):
            try:
                asyncio.run(send_daily_report())
                last_sent_date = now.date()
                log.info("Daily report sent.")
            except Exception as e:
                log.error(f"Daily report failed: {e}")
        time.sleep(30)   # check every 30 seconds


# ─────────────────────────────────────────────────────────
#  TELEGRAM POLLING  —  listens for your Telegram messages
# ─────────────────────────────────────────────────────────

def telegram_loop():
    """Runs the Telegram bot polling in its own thread."""
    tg_app = build_telegram_app()
    tg_app.run_polling(drop_pending_updates=True)


# ─────────────────────────────────────────────────────────
#  STARTUP
# ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s"
    )

    log.info("Initialising database...")
    init_db()
    log.info("Database ready.")

    # Start daily scheduler in background thread
    t_sched = threading.Thread(target=scheduler_loop, daemon=True, name="scheduler")
    t_sched.start()
    log.info("Scheduler started — daily report at %02d:%02d.", DAILY_REPORT_HOUR, DAILY_REPORT_MINUTE)

    # Start Telegram bot in background thread
    t_tg = threading.Thread(target=telegram_loop, daemon=True, name="telegram")
    t_tg.start()
    log.info("Telegram bot polling started.")

    # Run Flask in the main thread (Railway expects a web server)
    import os
    port = int(os.environ.get("PORT", 8080))
    log.info(f"Flask webhook server starting on port {port}...")
    flask_app.run(host="0.0.0.0", port=port)
