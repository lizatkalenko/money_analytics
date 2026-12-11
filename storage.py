# def load(filename):
#     records = []
#     try:  
#         f = open(filename, "r", encoding="utf-8")
#     except FileNotFoundError:
#         return records 
#     with f:
#         for line in f:
#             line = line.strip()
#             if line == "":
#                 continue
#             parts = line.split(";")
#             try:
#                 record = {
#                     "name": parts[0],
#                     "category": parts[1],
#                     "amount": float(parts[2]),
#                     "due_date": parts[3],
#                     "status": parts[4],
#                 }
#             except (IndexError, ValueError):
#                 print("пропущено пошкоджений рядок:", line)
#                 continue
#             records.append(record)
#     return records

# def save(filename, records):
#     with open(filename, "w", encoding="utf-8") as f:
#         for r in records:
#             f.write(f"{r['name']};{r['category']};{r['amount']};{r['due_date']};{r['status']}\n")

import os
import sqlite3
from models import Payment
from datetime import datetime

DB = "data.db"

def connect():
    """Підключається до бази даних."""
    conn = sqlite3.connect(os.environ.get("DB_PATH", DB))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init():
    """Створює таблиці, якщо їх ще немає."""
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category_id INTEGER NOT NULL REFERENCES categories(id),
                amount REAL NOT NULL CHECK (amount >= 0),
                due_date TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                action TEXT NOT NULL,
                item_id INTEGER,
                details TEXT
            )
        """)

def load(category=None):
    """Повертає список об'єктів Payment, за бажанням лише однієї категорії."""
    query = """
        SELECT p.id, p.name, c.name AS category, p.amount, p.due_date, p.status
        FROM payments AS p
        JOIN categories AS c ON c.id = p.category_id
    """
    params = ()

    if category is not None:
        query += " WHERE c.name = ?"
        params = (category,)

    query += " ORDER BY p.due_date"

    with connect() as conn:
        rows = conn.execute(query, params).fetchall()

    return [Payment.from_row(row) for row in rows]

def totals_by_category(month=None):
    """Звіт через JOIN: сума платежів за кожною категорією."""
    query = """
        SELECT c.name AS category, SUM(p.amount) AS total
        FROM payments AS p
        JOIN categories AS c ON c.id = p.category_id
    """
    params = ()

    if month is not None:
        query += " WHERE p.due_date LIKE ?"
        params = (month + "-%",)

    query += " GROUP BY c.id ORDER BY total DESC"

    with connect() as conn:
        rows = conn.execute(query, params).fetchall()

    return {row["category"]: row["total"] for row in rows}

def get_or_create_category(conn, name):
    """Повертає id категорії; якщо такої ще немає, створює її."""
    name = name.strip().lower()

    row = conn.execute(
        "SELECT id FROM categories WHERE name = ?", (name,)
    ).fetchone()

    if row is not None:
        return row["id"]

    cursor = conn.execute(
        "INSERT INTO categories (name) VALUES (?)", (name,)
    )
    return cursor.lastrowid

def add(payment):
    """Додає платіж (об'єкт Payment) і повертає його внутрішній ID."""
    with connect() as conn:
        category_id = get_or_create_category(conn, payment.category)

        cursor = conn.execute(
            """
            INSERT INTO payments (name, category_id, amount, due_date, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payment.name,
                category_id,
                payment.amount,
                payment.due_date,
                payment.status,
            )
        )
        payment_id = cursor.lastrowid

        conn.execute(
            "INSERT INTO audit_log (ts, action, item_id, details) VALUES (?, ?, ?, ?)",
            (datetime.now().isoformat(), "add", payment_id, payment.name)
        )

        return payment_id

def update_payment(payment_id, field, value):
    queries = {
        "name": "UPDATE payments SET name = ? WHERE id = ?",
                "category": "UPDATE payments SET category_id = ? WHERE id = ?",
        "amount": "UPDATE payments SET amount = ? WHERE id = ?",
        "due_date": "UPDATE payments SET due_date = ? WHERE id = ?",
        "status": "UPDATE payments SET status = ? WHERE id = ?"
    }

    if field not in queries:
        return False

    with connect() as conn:
        if field == "category":
            value = get_or_create_category(conn, value)
        cursor = conn.execute(
            queries[field],
            (value, payment_id)
        )
        return cursor.rowcount > 0


def delete_payment(payment_id):
    """Видаляє платіж за ID. Повертає True, якщо платіж існував."""
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM payments WHERE id = ?",
            (payment_id,)
        )
        deleted = cursor.rowcount > 0

        if deleted:
            conn.execute(
                "INSERT INTO audit_log (ts, action, item_id) VALUES (?, ?, ?)",
                (datetime.now().isoformat(), "delete", payment_id)
            )

        return deleted

def load_log(limit=50):
    """Повертає останні записи журналу дій, найновіші першими."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, ts, action, item_id, details
            FROM audit_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

    return [dict(row) for row in rows]