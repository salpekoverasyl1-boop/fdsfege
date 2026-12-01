import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.orders import Order, OrderStatus, order_from_db, order_to_dict, order_to_json


def make(**overrides):
    data = {"id": 1, "email": "User@Example.com", "amount": "99.90"}
    data.update(overrides)
    return Order(**data)


# --- валидные сценарии ---

def test_valid_order_defaults():
    order = make()
    assert order.email == "user@example.com"
    assert order.amount == Decimal("99.90")
    assert order.status == OrderStatus.NEW.value
    assert order.items == []


@pytest.mark.parametrize("status", [s.value for s in OrderStatus])
def test_all_allowed_statuses(status):
    assert make(status=status).status == status


def test_order_with_items():
    order = make(items=[{"sku": "A-1", "quantity": 2, "price": "10.00"}])
    assert order.items[0].quantity == 2


def test_from_orm_attributes():
    item = SimpleNamespace(sku="B-2", quantity=1, price=Decimal("5.50"))
    row = SimpleNamespace(
        id=7, email="db@shop.io", amount=Decimal("5.50"), status="paid", items=[item]
    )
    order = order_from_db(row)
    assert order.id == 7
    assert order.status == "paid"
    assert order.items[0].sku == "B-2"


def test_serialization_dict_and_json():
    order = make(status="shipped")
    data = order_to_dict(order)
    assert data == {
        "id": 1,
        "email": "user@example.com",
        "amount": Decimal("99.90"),
        "status": "shipped",
        "items": [],
    }
    parsed = json.loads(order_to_json(order))
    assert parsed["amount"] == "99.90"
    assert parsed["status"] == "shipped"


# --- невалидные сценарии ---

@pytest.mark.parametrize("amount", [0, -1, "-0.01"])
def test_non_positive_amount_rejected(amount):
    with pytest.raises(ValidationError, match="greater than 0"):
        make(amount=amount)


def test_amount_too_many_decimals_rejected():
    with pytest.raises(ValidationError):
        make(amount="1.001")


@pytest.mark.parametrize("email", ["plain", "a@b", "a b@c.com", "@x.com", ""])
def test_invalid_email_rejected(email):
    with pytest.raises(ValidationError, match="invalid email format"):
        make(email=email)


def test_unknown_status_rejected():
    with pytest.raises(ValidationError):
        make(status="refunded")


def test_extra_field_rejected():
    with pytest.raises(ValidationError):
        make(comment="hi")


def test_invalid_item_rejected():
    with pytest.raises(ValidationError):
        make(items=[{"sku": "", "quantity": 0, "price": "1.00"}])
