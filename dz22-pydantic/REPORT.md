# ДЗ, урок 2: агентный цикл и Context7 MCP

## Структура
- `legacy/orders_before.py` — исходный модуль: словари и ручные проверки.
- `.github/prompts/pydantic-upgrade.prompt.md` — агентный промпт (этап 2), запуск: `/pydantic-upgrade`.
- `app/orders.py` — модуль после перевода на Pydantic v2.
- `tests/test_orders.py` — 20 тестов: валидные и невалидные сценарии.

## Этап 1. Устаревшие конструкции, которые модель выдаёт без Context7
| Pydantic v1 (устарело)            | Pydantic v2 (актуально)                         |
|-----------------------------------|-------------------------------------------------|
| `@validator("email")`             | `@field_validator("email")` + `@classmethod`    |
| `class Config: orm_mode = True`   | `model_config = ConfigDict(from_attributes=True)` |
| `Order.from_orm(row)`             | `Order.model_validate(row)`                     |
| `.dict()`                         | `.model_dump()`                                 |
| `.json()`                         | `.model_dump_json()`                            |
| `Field(..., regex=...)`           | `Field(..., pattern=...)`                       |

## Этап 3. Результат проверок
```
ruff check --fix .   -> All checks passed!
pytest               -> 20 passed
```
Невалидные данные вызывают `pydantic.ValidationError` (а не `ValueError`, как в старом коде), тесты это учитывают.

## Этап 4. Чек-лист Code Review
- [x] `@field_validator` + `@classmethod` для email
- [x] `model_config = ConfigDict(from_attributes=True, extra="forbid", ...)`
- [x] `.model_dump()` / `.model_dump_json()`
- [x] Сумма: `Decimal`, `Field(gt=0, decimal_places=2)`; статусы через `Enum`
- [x] Нет `@validator`, `class Config`, `orm_mode`, `.dict()`, `.json()`
- [x] Нет захардкоженных значений и лишних файлов (папка `legacy/` оставлена только для сравнения «до/после», ruff её исключает)
