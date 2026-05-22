"""
============================================================
  db.py  —  Database layer (PostgreSQL via Supabase)
============================================================
"""

import psycopg2
import psycopg2.extras
from datetime import date, datetime
from typing import Optional
from config import DATABASE_URL


def get_conn():
    return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)


def init_db():
    """Create tables if they don't exist. Run once on startup."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id           SERIAL PRIMARY KEY,
                    date         DATE NOT NULL,
                    amount       NUMERIC(12,2) NOT NULL,
                    merchant     TEXT,
                    category     TEXT DEFAULT 'other',
                    card         TEXT,
                    bank         TEXT,
                    source       TEXT DEFAULT 'sms',
                    raw_text     TEXT,
                    imported_at  TIMESTAMPTZ DEFAULT NOW()
                );

                CREATE INDEX IF NOT EXISTS idx_txn_date     ON transactions(date);
                CREATE INDEX IF NOT EXISTS idx_txn_category ON transactions(category);
                CREATE INDEX IF NOT EXISTS idx_txn_card     ON transactions(card);

                CREATE TABLE IF NOT EXISTS pending_clarifications (
                    id          SERIAL PRIMARY KEY,
                    txn_id      INTEGER REFERENCES transactions(id),
                    message_id  BIGINT,
                    created_at  TIMESTAMPTZ DEFAULT NOW(),
                    resolved    BOOLEAN DEFAULT FALSE
                );

                CREATE TABLE IF NOT EXISTS merchant_memory (
                    raw_pattern TEXT PRIMARY KEY,
                    category    TEXT NOT NULL,
                    last_seen   TIMESTAMPTZ DEFAULT NOW()
                );
            """)
        conn.commit()


def save_transaction(txn: dict) -> int:
    """Insert a transaction and return its ID."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO transactions(date, amount, merchant, category, card, bank, source, raw_text)
                VALUES (%(date)s, %(amount)s, %(merchant)s, %(category)s,
                        %(card)s, %(bank)s, %(source)s, %(raw_text)s)
                RETURNING id
            """, txn)
            txn_id = cur.fetchone()["id"]
        conn.commit()
    return txn_id


def get_monthly_spend(year: int = None, month: int = None) -> float:
    """Total spend for a given month (defaults to current month)."""
    today = date.today()
    year  = year  or today.year
    month = month or today.month
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COALESCE(SUM(amount), 0)
                FROM transactions
                WHERE EXTRACT(YEAR FROM date)  = %s
                  AND EXTRACT(MONTH FROM date) = %s
                  AND category != 'finance'
            """, (year, month))
            return float(cur.fetchone()["coalesce"])


def get_category_spend(category: str, year: int = None, month: int = None) -> float:
    """Spend for a specific category this month."""
    today = date.today()
    year  = year  or today.year
    month = month or today.month
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COALESCE(SUM(amount), 0)
                FROM transactions
                WHERE category = %s
                  AND EXTRACT(YEAR FROM date)  = %s
                  AND EXTRACT(MONTH FROM date) = %s
            """, (category, year, month))
            return float(cur.fetchone()["coalesce"])


def get_today_transactions() -> list:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, date, amount, merchant, category, card, bank
                FROM transactions
                WHERE date = CURRENT_DATE
                ORDER BY imported_at DESC
            """)
            return [dict(r) for r in cur.fetchall()]


def get_this_month_summary() -> dict:
    """Returns spend per category for the current month."""
    today = date.today()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT category,
                       COUNT(*)            AS txn_count,
                       SUM(amount)         AS total,
                       MAX(imported_at)    AS last_txn
                FROM transactions
                WHERE EXTRACT(YEAR FROM date)  = %s
                  AND EXTRACT(MONTH FROM date) = %s
                GROUP BY category
                ORDER BY total DESC
            """, (today.year, today.month))
            rows = cur.fetchall()
            return {r["category"]: {
                "total": float(r["total"]),
                "count": r["txn_count"]
            } for r in rows}


def get_pending_clarifications(limit: int = 10) -> list:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT t.id, t.amount, t.raw_text, t.date, pc.message_id
                FROM pending_clarifications pc
                JOIN transactions t ON t.id = pc.txn_id
                WHERE pc.resolved = FALSE
                ORDER BY pc.created_at ASC
                LIMIT %s
            """, (limit,))
            return [dict(r) for r in cur.fetchall()]


def save_pending_clarification(txn_id: int, message_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO pending_clarifications(txn_id, message_id)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
            """, (txn_id, message_id))
        conn.commit()


def resolve_clarification(txn_id: int, category: str):
    """Mark a clarification resolved and update the transaction category."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE transactions SET category = %s WHERE id = %s",
                (category, txn_id)
            )
            cur.execute(
                "UPDATE pending_clarifications SET resolved = TRUE WHERE txn_id = %s",
                (txn_id,)
            )

            # Remember merchant → category for next time
            cur.execute("SELECT merchant FROM transactions WHERE id = %s", (txn_id,))
            row = cur.fetchone()
            if row and row["merchant"]:
                cur.execute("""
                    INSERT INTO merchant_memory(raw_pattern, category)
                    VALUES (%s, %s)
                    ON CONFLICT (raw_pattern) DO UPDATE SET category = EXCLUDED.category
                """, (row["merchant"].lower(), category))
        conn.commit()


def get_last_n_transactions(n: int = 10) -> list:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, date, amount, merchant, category, card, bank
                FROM transactions
                ORDER BY imported_at DESC
                LIMIT %s
            """, (n,))
            return [dict(r) for r in cur.fetchall()]
