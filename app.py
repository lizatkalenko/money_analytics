from flask import Flask, request, jsonify, abort
from flask_cors import CORS
from models import Payment
import storage
import logic
import os

ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN")

def require_admin():
    if request.headers.get("X-Admin-Token") != ADMIN_TOKEN:
        abort(403)

app = Flask(__name__)
CORS(app, origins=[
    "https://paylist.pp.ua",
    "http://localhost:8080"
])
storage.init()


@app.get("/payments")
def list_payments():
    category = request.args.get("category")
    payments = storage.load(category)
    return jsonify([p.to_dict() for p in payments])

@app.post("/payments")
def add_payment():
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

    new_id = storage.add(payment)
    return jsonify({"id": new_id}), 201

@app.delete("/admin/payments/<int:payment_id>")
def delete_payment(payment_id):
    require_admin()

    if storage.delete_payment(payment_id):
        return jsonify({"deleted": payment_id})
    return jsonify({"error": "платіж не знайдено"}), 404

@app.put("/admin/payments/<int:payment_id>")
def edit_payment(payment_id):
    require_admin()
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

    for field, value in updates.items():
        if not storage.update_payment(payment_id, field, value):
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
    records = storage.load()
    return jsonify(logic.make_report(records))
    result["by_category"] = storage.totals_by_category()
    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)
