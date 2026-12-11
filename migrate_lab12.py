import os
import sqlite3
from datetime import datetime
from getpass import getpass

from werkzeug.security import generate_password_hash


DB = os.environ.get("DB_PATH", "data.db")


def migrate():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        conn.execute("BEGIN")

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }

        if "payments" not in tables:
            raise RuntimeError("Таблицю payments не знайдено.")

        payment_columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(payments)").fetchall()
        }

        if "user_id" in payment_columns:
            raise RuntimeError(
                "У payments вже є user_id. "
                "Перевірте базу перед повторним запуском."
            )

        login = input("Введіть логін першого користувача: ").strip()
        if not login:
            raise ValueError("Логін не може бути порожнім.")

        password = getpass("Введіть пароль: ")
        if len(password) < 8:
            raise ValueError("Пароль має містити щонайменше 8 символів.")

        password_confirm = getpass("Повторіть пароль: ")
        if password != password_confirm:
            raise ValueError("Паролі не збігаються.")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                login TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                is_admin INTEGER NOT NULL DEFAULT 0,
                created TEXT NOT NULL
            )
        """)

        user_id = conn.execute(
            """
            INSERT INTO users (login, password_hash, is_admin, created)
            VALUES (?, ?, 0, ?)
            """,
            (
                login,
                generate_password_hash(password, method="pbkdf2:sha256"),
                datetime.now().isoformat(),
            ),
        ).lastrowid

        conn.execute(
            """
            ALTER TABLE payments
            ADD COLUMN user_id INTEGER REFERENCES users(id)
            """
        )

        conn.execute(
            "UPDATE payments SET user_id = ?",
            (user_id,),
        )

        if "audit_log" in tables:
            audit_columns = {
                row[1]
                for row in conn.execute(
                    "PRAGMA table_info(audit_log)"
                ).fetchall()
            }

            if "user_id" not in audit_columns:
                conn.execute(
                    """
                    ALTER TABLE audit_log
                    ADD COLUMN user_id INTEGER REFERENCES users(id)
                    """
                )

            conn.execute(
                "UPDATE audit_log SET user_id = ? WHERE user_id IS NULL",
                (user_id,),
            )

        conn.commit()
        print("Міграцію лабораторної № 12 успішно виконано.")
        print(f"Створено користувача: {login}")
        print(f"До користувача прив'язано платежі: {conn.execute('SELECT COUNT(*) FROM payments WHERE user_id = ?', (user_id,)).fetchone()[0]}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()