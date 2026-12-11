from flask import Flask, request, jsonify, abort, session
from flask_cors import CORS
from models import Payment
import re
import storage
import logic
import os
import sqlite3
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "1") == "1"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_DOMAIN"] = os.environ.get("COOKIE_DOMAIN", ".paylist.pp.ua") or None

CORS(
    app,
    origins=[
        "https://paylist.pp.ua",
        "http://localhost:8080"
    ],
    supports_credentials=True
)

storage.init()

@app.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    login, password = data.get("login", "").strip(), data.get("password", "")
    if len(login) < 3 or len(password) < 8:
        return jsonify({"error": "логін від 3 символів, пароль від 8"}), 400
    try:
        user_id = storage.add_user(login, generate_password_hash(password, method="pbkdf2:sha256"))
    except sqlite3.IntegrityError:
        return jsonify({"error": "логін зайнятий"}), 409
    session["user_id"] = user_id
    return jsonify({"id": user_id}), 201


@app.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    user = storage.get_user_by_login(data.get("login", ""))
    if user is None or not check_password_hash(user["password_hash"], data.get("password", "")):
        return jsonify({"error": "неправильний логін або пароль"}), 401
    session["user_id"] = user["id"]
    return jsonify({"id": user["id"]})


@app.post("/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


def current_user():
    """Повертає рядок users для поточної сесії або зупиняє запит з 401."""
    user_id = session.get("user_id")
    if user_id is None:
        abort(401)
    user = storage.get_user(user_id)
    if user is None:
        session.clear()
        abort(401)
    return user


def require_admin():
    user = current_user()
    if not user["is_admin"]:
        abort(403)
    return user

@app.get("/payments")
def list_payments():
    user = current_user()
    category = request.args.get("category")
    payments = storage.load(user["id"], category)
    return jsonify([p.to_dict() for p in payments])

@app.post("/payments")
def add_payment():
    user = current_user()

    data = request.get_json(silent=True)

    if data is None:
        return jsonify({"error": "очікується JSON"}), 400

    for field in ("name", "category", "amount", "due_date", "status"):
        if field not in data:
            return jsonify({"error": f"немає поля {field}"}), 400

    try:
        amount = float(data["amount"])
    except (ValueError, TypeError):
        return jsonify({"error": "amount має бути числом"}), 400

    if amount < 0:
        return jsonify({"error": "сума не може бути від'ємною"}), 400

    payment = Payment(
        data["name"],
        data["category"],
        amount,
        data["due_date"],
        data["status"]
    )

    new_id = storage.add(payment, user["id"])
    return jsonify({"id": new_id}), 201

@app.delete("/payments/<int:payment_id>")
def delete_payment(payment_id):
    user = current_user()

    if storage.delete_payment(payment_id, user["id"]):
        return jsonify({"deleted": payment_id})
    return jsonify({"error": "платіж не знайдено"}), 404

@app.put("/payments/<int:payment_id>")
def edit_payment(payment_id):
    user = current_user()
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "очікується непорожній JSON-об'єкт"}), 400

    allowed_fields = ("name", "category", "amount", "due_date", "status")

    for field in data:
        if field not in allowed_fields:
            return jsonify({"error": f"невідоме поле: {field}"}), 400

    updates = data.copy()

    if "amount" in updates:
        try:
            updates["amount"] = float(updates["amount"])
        except (ValueError, TypeError):
            return jsonify({"error": "amount має бути числом"}), 400

        if updates["amount"] < 0:
            return jsonify({"error": "сума не може бути від'ємною"}), 400

    for field in ("name", "category", "due_date", "status"):
        if field in updates:
            if not isinstance(updates[field], str):
                return jsonify({"error": f"{field} має бути текстом"}), 400

            if not updates[field].strip():
                return jsonify({"error": f"{field} не може бути порожнім"}), 400

    if not storage.update_payment(payment_id, updates, user["id"]):
        return jsonify({"error": "платіж не знайдено"}), 404

    return jsonify({"updated": payment_id})

@app.get("/admin/log")
def audit_log():
    require_admin()

    limit = request.args.get("limit", 50, type=int)
    if limit < 1:
        return jsonify({"error": "limit має бути додатним числом"}), 400

    return jsonify(storage.load_log(limit))

@app.get("/report")
def report():
    user = current_user()
    month = request.args.get("month")

    if month is not None and not re.fullmatch(r"\d{4}-\d{2}", month):
        return jsonify({"error": "month має бути у форматі РРРР-ММ"}), 400

    records = storage.load(user["id"])
    result = logic.make_report(records, month)
    result["by_category"] = storage.totals_by_category(user["id"], month)
    return jsonify(result)

@app.get("/health")
def health():
    try:
        storage.connect().execute("SELECT 1").fetchone()
        return jsonify({"status": "ok"})
    except Exception:
        return jsonify({"status": "db_error"}), 503

if __name__ == "__main__":
    app.run(debug=True)
