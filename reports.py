"""
============================================================
  reports.py  —  Builds Telegram messages for daily
                 summaries and budget warnings
============================================================
"""

from datetime import date


CAT_EMOJI = {
    "food":          "🍔",
    "groceries":     "🛒",
    "travel":        "✈️",
    "shopping":      "🛍️",
    "utilities":     "💡",
    "health":        "💊",
    "entertainment": "🎬",
    "fuel":          "⛽",
    "finance":       "🏦",
    "other":         "💳",
    "unknown":       "❓",
}


def filled_bar(pct: int, width: int = 8) -> str:
    filled = int(min(pct, 100) / 100 * width)
    return "▓" * filled + "░" * (width - filled)


def build_daily_report(summary: dict, budgets: dict) -> str:
    """Build the evening daily report message."""
    today    = date.today()
    month_nm = today.strftime("%B %Y")

    total_spent = sum(v["total"] for v in summary.values())
    total_budget = sum(budgets.values())
    overall_pct  = min(100, int(total_spent / total_budget * 100)) if total_budget else 0

    lines = [
        f"📊 *Monthly spending report — {month_nm}*\n",
        f"Total: ₹{total_spent:,.0f} of ₹{total_budget:,.0f}  ({overall_pct}%)\n",
    ]

    # Per-category rows
    for cat, limit in sorted(budgets.items(), key=lambda x: summary.get(x[0], {}).get("total", 0), reverse=True):
        data  = summary.get(cat, {"total": 0, "count": 0})
        spent = data["total"]
        count = data["count"]
        pct   = min(100, int(spent / limit * 100)) if limit else 0
        bar   = filled_bar(pct)
        emoji = CAT_EMOJI.get(cat, "💳")
        warn  = " 🔴" if pct >= 90 else (" 🟡" if pct >= 75 else "")

        lines.append(
            f"{emoji} *{cat.title()}*{warn}\n"
            f"   {bar} {pct}%  —  ₹{spent:,.0f} / ₹{limit:,.0f}  ({count} txns)\n"
        )

    # Unknown transactions notice
    unknown = summary.get("unknown", {})
    if unknown.get("count", 0):
        lines.append(
            f"\n❓ *{unknown['count']} unclassified transactions* — ₹{unknown.get('total',0):,.0f}\n"
            f"   Type /pending to classify them."
        )

    # Tip from Claude would go here (omitted to keep report fast)
    lines.append(f"\nType /ask followed by any question about your spending.")

    return "\n".join(lines)


def build_budget_warning(category: str, spent: float, limit: float) -> str:
    """Build an over-budget warning message."""
    pct   = min(100, int(spent / limit * 100)) if limit else 0
    emoji = CAT_EMOJI.get(category, "💳")
    bar   = filled_bar(pct)
    remaining = max(0, limit - spent)

    if pct >= 100:
        status = "🔴 *BUDGET EXCEEDED*"
        tip    = f"You have gone ₹{spent - limit:,.0f} over your {category} budget."
    elif pct >= 90:
        status = "🔴 *Almost at limit*"
        tip    = f"Only ₹{remaining:,.0f} left in {category} budget this month."
    else:
        status = "🟡 *Budget warning*"
        tip    = f"₹{remaining:,.0f} remaining in {category} budget."

    return (
        f"{emoji} {status}\n\n"
        f"*{category.title()}* spending:\n"
        f"   {bar} {pct}%\n"
        f"   ₹{spent:,.0f} of ₹{limit:,.0f}\n\n"
        f"{tip}"
    )
