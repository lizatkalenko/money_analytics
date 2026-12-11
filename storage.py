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
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                login TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                is_admin INTEGER NOT NULL DEFAULT 0,
                created TEXT NOT NULL
            )
        """)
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
                status TEXT NOT NULL,
                user_id INTEGER NOT NULL REFERENCES users(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                action TEXT NOT NULL,
                item_id INTEGER,
                details TEXT,
                user_id INTEGER REFERENCES users(id)
            )
        """)

def load(user_id, category=None):
    """Повертає платежі користувача, за бажанням лише однієї категорії."""
    query = """
        SELECT p.id, p.name, c.name AS category, p.amount, p.due_date, p.status
        FROM payments AS p
        JOIN categories AS c ON c.id = p.category_id
        WHERE p.user_id = ?
    """
    params = (user_id,)

    if category is not None:
        query += " AND c.name = ?"
        params = (user_id, category)

    query += " ORDER BY p.due_date"

    with connect() as conn:
        rows = conn.execute(query, params).fetchall()

    return [Payment.from_row(row) for row in rows]

def totals_by_category(user_id, month=None):
    """Звіт через JOIN: сума платежів користувача за кожною категорією."""
    query = """
        SELECT c.name AS category, SUM(p.amount) AS total
        FROM payments AS p
        JOIN categories AS c ON c.id = p.category_id
        WHERE p.user_id = ?
    """
    params = (user_id,)

    if month is not None:
        query += " AND p.due_date LIKE ?"
        params = (user_id, month + "-%")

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

def add(payment, user_id):
    """Додає платіж користувача й повертає його внутрішній ID."""
    with connect() as conn:
        category_id = get_or_create_category(conn, payment.category)

        cursor = conn.execute(
            """
            INSERT INTO payments (name, category_id, amount, due_date, status, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payment.name,
                category_id,
                payment.amount,
                payment.due_date,
                payment.status,
                user_id,
            )
        )
        payment_id = cursor.lastrowid

        conn.execute(
            """
            INSERT INTO audit_log (ts, action, item_id, details, user_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(),
                "add",
                payment_id,
                payment.name,
                user_id,
            )
        )

        return payment_id

def update_payment(payment_id, updates, user_id):
    """Оновлює поля платежу користувача в межах однієї транзакції."""
    allowed_fields = ("name", "category", "amount", "due_date", "status")

    if not updates or any(field not in allowed_fields for field in updates):
        return False

    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM payments WHERE id = ? AND user_id = ?",
            (payment_id, user_id)
        ).fetchone()

        if row is None:
            return False

        for field, value in updates.items():
            if field == "category":
                value = get_or_create_category(conn, value)
                conn.execute(
                    "UPDATE payments SET category_id = ? WHERE id = ? AND user_id = ?",
                    (value, payment_id, user_id)
                )
            else:
                conn.execute(
                    f"UPDATE payments SET {field} = ? WHERE id = ? AND user_id = ?",
                    (value, payment_id, user_id)
                )

        conn.execute(
            """
            INSERT INTO audit_log (ts, action, item_id, details, user_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(),
                "update",
                payment_id,
                ", ".join(updates.keys()),
                user_id
            )
        )

        return True


def delete_payment(payment_id, user_id):
    """Видаляє платіж користувача за ID. Повертає True, якщо платіж існував."""
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM payments WHERE id = ? AND user_id = ?",
            (payment_id, user_id)
        )
        deleted = cursor.rowcount > 0

        if deleted:
            conn.execute(
                """
                INSERT INTO audit_log (ts, action, item_id, user_id)
                VALUES (?, ?, ?, ?)
                """,
                (datetime.now().isoformat(), "delete", payment_id, user_id)
            )

        return deleted

def load_log(limit=50):
    """Повертає останні записи журналу дій усіх користувачів, найновіші першими."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, ts, action, item_id, details, user_id
            FROM audit_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

    return [dict(row) for row in rows]

def add_user(login, password_hash):
    """Створює користувача й повертає його id."""
    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (login, password_hash, created)
            VALUES (?, ?, ?)
            """,
            (login, password_hash, datetime.now().isoformat())
        )
        return cursor.lastrowid


def get_user_by_login(login):
    """Знаходить користувача за логіном."""
    with connect() as conn:
        row = conn.execute(
            "SELECT id, login, password_hash, is_admin, created FROM users WHERE login = ?",
            (login,)
        ).fetchone()
    return dict(row) if row is not None else None


def get_user(user_id):
    """Знаходить користувача за id."""
    with connect() as conn:
        row = conn.execute(
            "SELECT id, login, password_hash, is_admin, created FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
    return dict(row) if row is not None else None