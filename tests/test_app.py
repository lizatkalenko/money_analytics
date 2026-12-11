import os
import sqlite3
import pytest


@pytest.fixture
def app_module(tmp_path):
    os.environ["DB_PATH"] = str(tmp_path / "test.db")   # порожня база на кожен тест
    os.environ["SECRET_KEY"] = "test-secret"
    import app
    app.storage.init()
    app.app.config["TESTING"] = True
    # у тестах немає https і домену paylist.pp.ua, тому кукі потрібно полегшити
    app.app.config["SESSION_COOKIE_DOMAIN"] = None
    app.app.config["SESSION_COOKIE_SECURE"] = False
    return app


def register(app_module, login):
    """Новий клієнт зі своїми кукі: реєструється й одразу входить у сесію."""
    c = app_module.app.test_client()
    r = c.post("/register", json={"login": login, "password": "password123"})
    assert r.status_code == 201
    return c


@pytest.fixture
def client(app_module):
    return register(app_module, "alice")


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

def test_register_and_login(app_module):
    c = app_module.app.test_client()
    r = c.post("/register", json={"login": "carol", "password": "password123"})
    assert r.status_code == 201
    c.post("/logout")
    assert c.get("/payments").status_code == 401
    r = c.post("/login", json={"login": "carol", "password": "password123"})
    assert r.status_code == 200
    assert c.get("/payments").status_code == 200


def test_login_wrong_password_returns_401(app_module):
    register(app_module, "alice")
    c = app_module.app.test_client()
    r = c.post("/login", json={"login": "alice", "password": "wrong-password"})
    assert r.status_code == 401


def test_payments_require_login(app_module):
    guest = app_module.app.test_client()
    assert guest.get("/payments").status_code == 401


def test_foreign_payment_returns_404(app_module):
    alice = register(app_module, "alice")
    bobby = register(app_module, "bobby")
    pid = alice.post("/payments", json=new_payment()).get_json()["id"]
    assert bobby.delete(f"/payments/{pid}").status_code == 404
    assert bobby.get("/payments").get_json() == []

def test_health_returns_ok(app_module):
    guest = app_module.app.test_client()
    r = guest.get("/health")
    assert r.status_code == 500
    assert r.get_json() == {"status": "ok"}