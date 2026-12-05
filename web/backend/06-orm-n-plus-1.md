# Проблема N+1 в ORM

Partially AI generated. Нашёл ошибку — issue / PR.

Не уязвимость, но главный убийца производительности API и частая причина «случайного DoS».

## Что происходит

```python
orders = Order.objects.all()[:50]     # 1 запрос
for order in orders:
    print(order.user.email)           # +1 запрос на КАЖДЫЙ заказ (ленивая загрузка)
# итого 51 запрос; на 1000 записей — 1001
```

Особенно коварно в API: цикл спрятан в сериализации (`ModelSchema` / `ModelSerializer` обращается к `order.user.email`), в коде хендлера его не видно.

## Как лечить в Django

| Связь | Метод | SQL |
|---|---|---|
| `ForeignKey`, `OneToOne` (вперёд) | `select_related("user")` | `JOIN` — один запрос |
| `ManyToMany`, обратный FK (`order.items`) | `prefetch_related("items")` | второй запрос `WHERE order_id IN (...)` |
| Нужен отфильтрованный prefetch | `Prefetch("items", queryset=Item.objects.filter(active=True))` | то же, с фильтром |
| Нужно только число | `annotate(items_count=Count("items"))` | агрегат в одном запросе |
| Нужны пара полей | `.only("id", "title")`, `.values(...)` | меньше данных |

```python
orders = (
    Order.objects
    .select_related("user", "project")
    .prefetch_related(Prefetch("items", queryset=Item.objects.only("id", "name", "order_id")))
    .annotate(items_count=Count("items"))
)
```

Ставьте это в **selector** (см. [структуру проекта](05-project-structure.md)), а не по месту в хендлерах.

## SQLAlchemy 2.0

```python
stmt = (
    select(Order)
    .options(
        joinedload(Order.user),       # аналог select_related
        selectinload(Order.items),     # аналог prefetch_related
    )
)
# Защита: запретить ленивую загрузку, чтобы N+1 падал ошибкой, а не тормозил
relationship(..., lazy="raise")
```

В async SQLAlchemy ленивая загрузка вообще не работает (будет `MissingGreenlet`), поэтому явный `selectinload` обязателен.

## Как находить

В Django нет встроенного «строгого режима». Инструменты:

- **django-debug-toolbar** — число и текст SQL на страницу (для API — его panel или `django-silk`).
- **Тест на число запросов** — лучший страж от регрессий:

  ```python
  def test_orders_list_queries(client, django_assert_num_queries):   # pytest-django
      OrderFactory.create_batch(20)
      with django_assert_num_queries(3):
          client.get("/api/orders/")
  ```

  В unittest — `self.assertNumQueries(3)`.
- Логирование SQL в dev: logger `django.db.backends` на уровне `DEBUG`.
- В SQLAlchemy — `echo=True` или событие `before_cursor_execute` со счётчиком.

## Почему это ещё и безопасность

Эндпоинт без лимита пагинации + N+1 = один запрос `?limit=100000` кладёт базу.
Всегда ограничивайте `limit` (например, `le=100`) — см. [чеклист](../../security/appsec/README.md).
