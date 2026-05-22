"""
============================================================
  BUDGET TRACKER BOT  —  bot.py
  Always-on cloud server: parses SMS, tracks budget,
  talks to you via Telegram, asks about unknown txns.
============================================================
"""

import os
import re
import json
import logging
import asyncio
from datetime import datetime, date
from typing import Optional

import anthropic
import psycopg2
import psycopg2.extras
from flask import Flask, request, jsonify
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

from config import (
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
    DATABASE_URL, ANTHROPIC_API_KEY,
    MONTHLY_BUDGETS, BANK_SMS_SENDERS
)
from parser import parse_sms_text
from db import (
    init_db, save_transaction, get_monthly_spend,
    get_category_spend, get_pending_clarifications,
    resolve_clarification, save_pending_clarification,
    get_today_transactions, get_this_month_summary
)
from reports import build_daily_report, build_budget_warning

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

flask_app = Flask(__name__)
bot = Bot(token=TELEGRAM_BOT_TOKEN)
anthropic_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


# ─────────────────────────────────────────────────────────
#  WEBHOOK: Receives forwarded SMS from Android app
# ─────────────────────────────────────────────────────────

@flask_app.route("/sms", methods=["POST"])
def receive_sms():
    """Called by SMS Forwarder app on your phone whenever a bank SMS arrives."""
    data = request.json or {}
    sms_body   = data.get("body", data.get("message", data.get("text", "")))
    sms_sender = data.get("from", data.get("sender", data.get("number", "")))

    log.info(f"SMS received from {sms_sender}: {sms_body[:80]}")

    if not sms_body:
        return jsonify({"status": "ignored", "reason": "empty body"}), 200

    # Only process bank SMS
    sender_up = sms_sender.upper().replace("-", "").replace(" ", "")
    is_bank = any(b in sender_up for b in BANK_SMS_SENDERS)
    if not is_bank:
        return jsonify({"status": "ignored", "reason": "not a bank sender"}), 200

    txn = parse_sms_text(sms_body, sms_sender)
    if not txn:
        return jsonify({"status": "ignored", "reason": "no transaction found"}), 200

    # Save to DB
    txn_id = save_transaction(txn)
    txn["id"] = txn_id

    # Send Telegram alert (run in background)
    asyncio.run(handle_new_transaction(txn))

    return jsonify({"status": "ok", "transaction_id": txn_id}), 200


@flask_app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "running", "time": datetime.now().isoformat()}), 200


# ─────────────────────────────────────────────────────────
#  TRANSACTION HANDLER  —  sends alert + budget status
# ─────────────────────────────────────────────────────────

async def handle_new_transaction(txn: dict):
    """Send Telegram message for each new transaction."""
    cat   = txn.get("category", "other")
    amt   = txn["amount"]
    merch = txn.get("merchant", "Unknown")
    card  = txn.get("card", "unknown")
    bank  = txn.get("bank", "Bank")

    # Budget progress for this category
    month_cat_spend = get_category_spend(cat)
    budget_limit    = MONTHLY_BUDGETS.get(cat, MONTHLY_BUDGETS.get("other", 5000))
    pct             = min(100, int(month_cat_spend / budget_limit * 100))
    bar             = filled_bar(pct)

    # Category emoji
    CAT_EMOJI = {
        "food": "🍔", "groceries": "🛒", "travel": "✈️",
        "shopping": "🛍️", "utilities": "💡", "health": "💊",
        "entertainment": "🎬", "fuel": "⛽", "finance": "🏦",
        "other": "💳"
    }
    emoji = CAT_EMOJI.get(cat, "💳")

    if cat == "unknown" or merch in ("Unknown", "POS", ""):
        # Ask user to clarify
        await ask_clarification(txn)
        return

    msg = (
        f"{emoji} *New transaction*\n"
        f"   ₹{amt:,.0f} at *{merch}*\n"
        f"   Card: {bank} {card}\n"
        f"   Category: {cat.title()}\n\n"
        f"*{cat.title()} budget this month*\n"
        f"   {bar}  {pct}%\n"
        f"   ₹{month_cat_spend:,.0f} of ₹{budget_limit:,.0f}"
    )

    # Add warning if over 80%
    if pct >= 90:
        msg += f"\n\n🔴 *Alert:* {cat.title()} budget is almost full!"
    elif pct >= 80:
        msg += f"\n\n🟡 *Warning:* {cat.title()} budget is 80% used."

    await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=msg,
        parse_mode="Markdown"
    )


async def ask_clarification(txn: dict):
    """Send a Telegram message asking what an unknown transaction is for."""
    raw = txn.get("raw_text", "")[:100]
    amt = txn["amount"]
    txn_id = txn.get("id", 0)

    keyboard = [
        [
            InlineKeyboardButton("🍔 Food",      callback_data=f"cat:{txn_id}:food"),
            InlineKeyboardButton("🛒 Groceries", callback_data=f"cat:{txn_id}:groceries"),
            InlineKeyboardButton("✈️ Travel",    callback_data=f"cat:{txn_id}:travel"),
        ],
        [
            InlineKeyboardButton("🛍️ Shopping",   callback_data=f"cat:{txn_id}:shopping"),
            InlineKeyboardButton("💡 Utilities",  callback_data=f"cat:{txn_id}:utilities"),
            InlineKeyboardButton("💊 Health",     callback_data=f"cat:{txn_id}:health"),
        ],
        [
            InlineKeyboardButton("🎬 Entertainment", callback_data=f"cat:{txn_id}:entertainment"),
            InlineKeyboardButton("⛽ Fuel",           callback_data=f"cat:{txn_id}:fuel"),
            InlineKeyboardButton("🏦 Finance",        callback_data=f"cat:{txn_id}:finance"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    msg = (
        f"❓ *Unknown transaction — help me categorize it*\n\n"
        f"   Amount: ₹{amt:,.0f}\n"
        f"   SMS: `{raw}`\n\n"
        f"Tap a category below, or reply with the name of what this is:"
    )

    sent = await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=msg,
        parse_mode="Markdown",
        reply_markup=reply_markup
    )

    # Store pending clarification
    save_pending_clarification(txn_id, sent.message_id)


# ─────────────────────────────────────────────────────────
#  TELEGRAM COMMAND HANDLERS
# ─────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 *Budget Tracker Bot is running!*\n\n"
        "I will alert you on every transaction and track your monthly budget.\n\n"
        "*Commands:*\n"
        "/today — today's spending\n"
        "/month — this month's summary\n"
        "/budget — budget status for all categories\n"
        "/setbudget — set monthly limits\n"
        "/ask — ask anything about your spending\n"
        "/pending — show unclassified transactions",
        parse_mode="Markdown"
    )


async def cmd_today(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    txns = get_today_transactions()
    if not txns:
        await update.message.reply_text("No transactions today yet. 🎉")
        return
    total = sum(t["amount"] for t in txns)
    lines = [f"*Today's spending — ₹{total:,.0f}*\n"]
    for t in txns:
        lines.append(f"  ₹{t['amount']:,.0f}  {t['merchant']}  _{t['category']}_")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_month(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    summary = get_this_month_summary()
    report  = build_daily_report(summary, MONTHLY_BUDGETS)
    await update.message.reply_text(report, parse_mode="Markdown")


async def cmd_budget(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    lines = ["*Monthly budget status*\n"]
    for cat, limit in MONTHLY_BUDGETS.items():
        spent = get_category_spend(cat)
        pct   = min(100, int(spent / limit * 100))
        bar   = filled_bar(pct)
        warn  = " 🔴" if pct >= 90 else (" 🟡" if pct >= 75 else "")
        lines.append(f"{cat.title():<14} {bar} {pct}%{warn}\n  ₹{spent:,.0f} / ₹{limit:,.0f}\n")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_ask(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Natural language Q&A powered by Claude."""
    question = " ".join(ctx.args) if ctx.args else ""
    if not question:
        await update.message.reply_text(
            "Ask me anything about your spending!\n"
            "Example: `/ask how much did I spend on food this week`",
            parse_mode="Markdown"
        )
        return

    await update.message.reply_text("Thinking... 🤔")

    summary = get_this_month_summary()
    today_txns = get_today_transactions()

    context = f"""
User's spending data:
- This month's summary by category: {json.dumps(summary)}
- Today's transactions: {json.dumps(today_txns)}
- Monthly budgets: {json.dumps(MONTHLY_BUDGETS)}
- Today's date: {date.today().isoformat()}

User question: {question}

Answer in 2-3 short sentences. Use ₹ for amounts. Be direct and helpful.
Give a specific insight or tip if relevant. Reply in plain text, no markdown.
"""
    resp = anthropic_client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        messages=[{"role": "user", "content": context}]
    )
    await update.message.reply_text(resp.content[0].text)


async def cmd_pending(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pending = get_pending_clarifications()
    if not pending:
        await update.message.reply_text("No unclassified transactions. ✅")
        return
    lines = [f"*{len(pending)} unclassified transactions:*\n"]
    for p in pending:
        lines.append(f"  #{p['id']}  ₹{p['amount']:,.0f}  `{p['raw_text'][:50]}`")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def handle_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Handle category button taps for unknown transactions."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    if len(parts) != 3 or parts[0] != "cat":
        return

    txn_id = int(parts[1])
    category = parts[2]

    resolve_clarification(txn_id, category)

    await query.edit_message_text(
        f"✅ Got it! Categorized as *{category.title()}*.\n"
        f"I'll remember this for similar transactions.",
        parse_mode="Markdown"
    )


async def handle_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Handle free-text replies — treat as category clarification or question."""
    text = update.message.text.strip()

    # Check if there's a pending clarification to resolve
    pending = get_pending_clarifications(limit=1)
    if pending:
        p = pending[0]
        # Use Claude to figure out the category from user's reply
        resp = anthropic_client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=50,
            messages=[{
                "role": "user",
                "content": (
                    f"Transaction: ₹{p['amount']} raw SMS: {p['raw_text']}\n"
                    f"User says this is: '{text}'\n"
                    f"Reply with ONLY one word — the best category from: "
                    f"food, groceries, travel, shopping, utilities, health, entertainment, fuel, finance, other"
                )
            }]
        )
        category = resp.content[0].text.strip().lower().split()[0]
        if category not in ("food","groceries","travel","shopping","utilities",
                            "health","entertainment","fuel","finance","other"):
            category = "other"

        resolve_clarification(p["id"], category)
        await update.message.reply_text(
            f"✅ Saved as *{category.title()}* — thanks!",
            parse_mode="Markdown"
        )
        return

    # Otherwise treat as a question
    ctx.args = text.split()
    await cmd_ask(update, ctx)


# ─────────────────────────────────────────────────────────
#  DAILY REPORT  —  called by scheduler at 9 PM
# ─────────────────────────────────────────────────────────

async def send_daily_report():
    summary = get_this_month_summary()
    report  = build_daily_report(summary, MONTHLY_BUDGETS)
    await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=report,
        parse_mode="Markdown"
    )


# ─────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────

def filled_bar(pct: int, width: int = 10) -> str:
    filled = int(pct / 100 * width)
    return "▓" * filled + "░" * (width - filled)


# ─────────────────────────────────────────────────────────
#  STARTUP
# ─────────────────────────────────────────────────────────

def build_telegram_app():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start",   cmd_start))
    app.add_handler(CommandHandler("today",   cmd_today))
    app.add_handler(CommandHandler("month",   cmd_month))
    app.add_handler(CommandHandler("budget",  cmd_budget))
    app.add_handler(CommandHandler("ask",     cmd_ask))
    app.add_handler(CommandHandler("pending", cmd_pending))
    app.add_handler(CallbackQueryHandler(handle_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    return app
