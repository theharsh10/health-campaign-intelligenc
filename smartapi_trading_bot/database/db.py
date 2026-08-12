import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    underlying TEXT NOT NULL,
    direction TEXT NOT NULL,
    score INTEGER NOT NULL,
    reasons TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    orderid TEXT NOT NULL,
    tradingsymbol TEXT NOT NULL,
    transaction_type TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    price REAL,
    status TEXT,
    paper INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_time TEXT NOT NULL,
    exit_time TEXT,
    tradingsymbol TEXT NOT NULL,
    direction TEXT NOT NULL,
    entry_price REAL NOT NULL,
    exit_price REAL,
    stop_loss REAL,
    target REAL,
    signal_score INTEGER,
    pnl REAL,
    exit_reason TEXT
);

CREATE TABLE IF NOT EXISTS daily_pnl (
    date TEXT PRIMARY KEY,
    pnl REAL NOT NULL DEFAULT 0,
    trades INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    context TEXT,
    message TEXT NOT NULL
);
"""


@contextmanager
def get_connection():
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA)


def log_signal(underlying, direction, score, reasons):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO signals (timestamp, underlying, direction, score, reasons) VALUES (?, ?, ?, ?, ?)",
            (datetime.now().isoformat(), underlying, direction, score, ", ".join(reasons)),
        )


def log_order(orderid, tradingsymbol, transaction_type, quantity, price, status, paper):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO orders
               (timestamp, orderid, tradingsymbol, transaction_type, quantity, price, status, paper)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (datetime.now().isoformat(), orderid, tradingsymbol, transaction_type,
             quantity, price, status, int(paper)),
        )


def open_trade(tradingsymbol, direction, entry_price, stop_loss, target, signal_score):
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO trades
               (entry_time, tradingsymbol, direction, entry_price, stop_loss, target, signal_score)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (datetime.now().isoformat(), tradingsymbol, direction, entry_price,
             stop_loss, target, signal_score),
        )
        return cursor.lastrowid


def close_trade(trade_id, exit_price, pnl, exit_reason):
    with get_connection() as conn:
        conn.execute(
            "UPDATE trades SET exit_time=?, exit_price=?, pnl=?, exit_reason=? WHERE id=?",
            (datetime.now().isoformat(), exit_price, pnl, exit_reason, trade_id),
        )

        today = datetime.now().date().isoformat()
        conn.execute(
            """INSERT INTO daily_pnl (date, pnl, trades) VALUES (?, ?, 1)
               ON CONFLICT(date) DO UPDATE SET pnl = pnl + excluded.pnl, trades = trades + 1""",
            (today, pnl),
        )


def log_error(context, message):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO errors (timestamp, context, message) VALUES (?, ?, ?)",
            (datetime.now().isoformat(), context, str(message)),
        )
