import os
import pytest

TOKEN = "test-token"
ADMIN = {"X-Admin-Token": TOKEN}


@pytest.fixture
def client(tmp_path):
    os.environ["DB_PATH"] = str(tmp_path / "test.db")   # порожня база на кожен тест
    os.environ["ADMIN_TOKEN"] = TOKEN
    import app
    app.storage.init()
    app.app.config["TESTING"] = True
    return app.app.test_client()


def new_payment(**changes):
    data = {
        "name": "Netflix",
        "category": "підписки",
        "amount": 300,
        "due_date": "2026-12-10",
        "status": "заплановано",
    }
    data.update(changes)
    return data


def test_add_and_list(client):
    r = client.post("/payments", json=new_payment())
    assert r.status_code == 201
    r = client.get("/payments")
    assert r.status_code == 200
    assert len(r.get_json()) == 1


def test_add_normalizes_category(client):
    client.post("/payments", json=new_payment(category=" Підписки "))
    payments = client.get("/payments").get_json()
    assert payments[0]["category"] == "підписки"


def test_add_rejects_text_amount(client):
    r = client.post("/payments", json=new_payment(amount="abc"))
    assert r.status_code == 400


def test_add_rejects_negative_amount(client):
    r = client.post("/payments", json=new_payment(amount=-5))
    assert r.status_code == 400


def test_add_rejects_missing_field(client):
    data = new_payment()
    del data["status"]
    assert client.post("/payments", json=data).status_code == 400


def test_add_rejects_non_json(client):
    assert client.post("/payments", data="не json").status_code == 400


def test_filter_by_category(client):
    client.post("/payments", json=new_payment(category="їжа"))
    client.post("/payments", json=new_payment(category="транспорт"))
    r = client.get("/payments?category=їжа")
    assert len(r.get_json()) == 1


def test_report_totals(client):
    client.post("/payments", json=new_payment(amount=100, status="оплачено"))
    client.post("/payments", json=new_payment(amount=50))
    report = client.get("/report").get_json()
    assert report["total"] == 150
    assert report["paid"] == 100
    assert report["by_category"] == {"підписки": 150}


def test_admin_delete_requires_token(client):
    client.post("/payments", json=new_payment())
    assert client.delete("/admin/payments/1").status_code == 403
    assert client.delete("/admin/payments/1", headers=ADMIN).status_code == 200


def test_admin_delete_missing_returns_404(client):
    assert client.delete("/admin/payments/999", headers=ADMIN).status_code == 404


def test_admin_log_records_add_and_delete(client):
    client.post("/payments", json=new_payment())
    client.delete("/admin/payments/1", headers=ADMIN)
    r = client.get("/admin/log", headers=ADMIN)
    assert r.status_code == 200
    actions = [row["action"] for row in r.get_json()]
    assert actions == ["delete", "add"]


def test_admin_log_requires_token(client):
    assert client.get("/admin/log").status_code == 403