"""Модели заказов на Pydantic v2."""

from __future__ import annotations

import re
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class OrderStatus(str, Enum):
    NEW = "new"
    PAID = "paid"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


class OrderItem(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    sku: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    price: Decimal = Field(gt=0, decimal_places=2)


class Order(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,  # замена orm_mode = True из v1
        extra="forbid",
        str_strip_whitespace=True,
        use_enum_values=True,
    )

    id: int = Field(gt=0)
    email: str
    amount: Decimal = Field(gt=0, decimal_places=2)
    status: OrderStatus = OrderStatus.NEW
    items: list[OrderItem] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not EMAIL_RE.fullmatch(value):
            raise ValueError("invalid email format")
        return value.lower()


def order_from_db(row: Any) -> Order:
    """Создаёт модель из ORM-объекта (атрибуты, а не словарь)."""
    return Order.model_validate(row)


def order_to_dict(order: Order) -> dict[str, Any]:
    return order.model_dump()


def order_to_json(order: Order) -> str:
    return order.model_dump_json()
