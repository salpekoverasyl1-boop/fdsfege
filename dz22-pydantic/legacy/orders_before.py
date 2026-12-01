"""Исходный модуль (до рефакторинга): заказы как нетипизированные словари и ручные проверки."""
import json
import re

ALLOWED_STATUSES = ["new", "paid", "shipped", "cancelled"]


def create_order(order_id, email, amount, status="new", items=None):
    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        raise ValueError("bad email")
    if amount <= 0:
        raise ValueError("amount must be positive")
    if status not in ALLOWED_STATUSES:
        raise ValueError("bad status")
    return {
        "id": order_id,
        "email": email,
        "amount": amount,
        "status": status,
        "items": items or [],
    }


def order_from_db(row):
    # row — объект ORM с атрибутами
    return create_order(row.id, row.email, row.amount, row.status, row.items)


def order_to_json(order):
    return json.dumps(order)
