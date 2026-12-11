import os
import sqlite3

DB = os.environ.get("DB_PATH", "data.db")


def migrate():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        conn.execute("BEGIN")

        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        table_names = [table[0] for table in tables]

        if "payments" not in table_names:
            raise RuntimeError("Таблицю payments не знайдено.")

        columns = [
            column[1]
            for column in conn.execute("PRAGMA table_info(payments)").fetchall()
        ]

        if "category_id" in columns:
            print("Міграцію вже виконано.")
            conn.rollback()
            return

        conn.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)

        old_rows = conn.execute(
            "SELECT id, name, category, amount, due_date, status FROM payments"
        ).fetchall()

        for row in old_rows:
            conn.execute(
                "INSERT OR IGNORE INTO categories (name) VALUES (?)",
                (row[2].strip().lower(),)
            )

        category_ids = dict(
            conn.execute("SELECT name, id FROM categories").fetchall()
        )

        conn.execute("""
            CREATE TABLE payments_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category_id INTEGER NOT NULL
                    REFERENCES categories(id),
                amount REAL NOT NULL CHECK (amount >= 0),
                due_date TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        for row in old_rows:
            conn.execute(
                """
                INSERT INTO payments_new
                    (id, name, category_id, amount, due_date, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    row[0],
                    row[1],
                    category_ids[row[2].strip().lower()],
                    row[3],
                    row[4],
                    row[5],
                )
            )

        conn.execute("DROP TABLE payments")
        conn.execute("ALTER TABLE payments_new RENAME TO payments")

        conn.commit()
        print("Міграцію успішно виконано.")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()