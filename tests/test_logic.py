import pytest

from models import Payment
from logic import (
    add_payment,
    find_payments,
    update_payment,
    delete_payment,
    make_report,
)


def make_payments():
    """Свіжий набір платежів для кожного тесту."""
    return [
        Payment("Netflix", "підписки", 300.0, "2026-12-10", "оплачено"),
        Payment("Англійська", "навчання", 4500.0, "2026-12-15", "заплановано"),
        Payment("Психолог", "здоровʼя", 7500.0, "2027-01-05", "відкладено гроші"),
    ]


def test_payment_rejects_text_amount():
    with pytest.raises(ValueError):
        Payment("Netflix", "підписки", "abc", "2026-12-10", "оплачено")


def test_add_payment_adds_to_list():
    records = []
    payment = make_payments()[0]
    add_payment(records, payment)
    assert len(records) == 1
    assert records[0].name == "Netflix"


def test_add_payment_rejects_negative_amount():
    records = []
    payment = Payment("Netflix", "підписки", -100, "2026-12-10", "оплачено")
    add_payment(records, payment)
    assert records == []


def test_find_payments_by_category_and_status():
    found = find_payments(make_payments(), category="навчання", status="заплановано")
    assert len(found) == 1
    assert found[0].name == "Англійська"


def test_find_payments_missing_category_returns_empty():
    assert find_payments(make_payments(), category="розстрочки") == []


def test_update_payment_changes_amount():
    records = make_payments()
    update_payment(records, 1, {"amount": 350.0})
    assert records[0].amount == 350.0


def test_update_payment_wrong_number_changes_nothing():
    records = make_payments()
    before = [p.to_dict() for p in records]
    update_payment(records, 0, {"amount": 999.0})
    assert [p.to_dict() for p in records] == before


def test_delete_payment_removes_by_number():
    records = make_payments()
    delete_payment(records, 2)
    assert len(records) == 2
    assert records[1].name == "Психолог"


def test_delete_payment_wrong_number_changes_nothing():
    records = make_payments()
    delete_payment(records, len(records) + 1)
    assert len(records) == 3


def test_make_report_for_month():
    report = make_report(make_payments(), "2026-12")
    assert report == {
        "total": 4800.0,
        "paid": 300.0,
        "unpaid": 4500.0,
        "by_category": {"підписки": 300.0, "навчання": 4500.0},
    }


def test_make_report_empty():
    assert make_report([]) == {
        "total": 0,
        "paid": 0,
        "unpaid": 0,
        "by_category": {},
    }