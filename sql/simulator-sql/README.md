# Симулятор SQL

Конспекты уроков курса [«Симулятор SQL»](https://karpov.courses/simulator-sql) (karpov.courses) и мои решения задач.
Курс работает с PostgreSQL через Redash на данных сервиса доставки продуктов.

| Урок | Конспект | Задачи | О чём |
|---|---|---|---|
| 1 | [SELECT, ORDER BY, LIMIT, CAST, COALESCE, CASE](01-select-order-by-limit-cast-coalesce-case.md) | [p1.sql](p1.sql) | структура запроса, сортировка, типы, `NULL`, строки, арифметика, `CASE`, трёхзначная логика |
| 2 | [WHERE, LIKE, IN, BETWEEN, IS NULL](02-where-like-in-between-is-null.md) | [p2.sql](p2.sql) | фильтрация, шаблоны, диапазоны дат, проверка на `NULL` |
| 3 | [DISTINCT, агрегаты, FILTER](03-distinct-aggregates-filter.md) | [p3.sql](p3.sql) | `DISTINCT`, `COUNT(*)` и `COUNT(col)`, `array_length`, `AGE`, `FILTER` |
| 4 | [GROUP BY, HAVING, DATE_TRUNC](04-group-by-having.md) | [p4.sql](p4.sql) | группировка, фильтрация групп, алиасы |
| 5 | [Подзапросы и CTE](05-subqueries-cte.md) | [p5.sql](p5.sql) | порядок выполнения, подзапросы в `FROM` / `WHERE` / `SELECT`, `WITH`, рекурсия |

## Таблицы курса

| Таблица | Колонки |
|---|---|
| `users` | `user_id`, `birth_date`, `sex` |
| `couriers` | `courier_id`, `birth_date`, `sex` |
| `products` | `product_id`, `name`, `price` |
| `orders` | `order_id`, `creation_time`, `product_ids` (массив) |
| `user_actions` | `user_id`, `order_id`, `action` (`create_order` / `cancel_order`), `time` |
| `courier_actions` | `courier_id`, `order_id`, `action` (например, `deliver_order`), `time` |

Маленькая копия части этих таблиц с тестами — в [sql_checks](../examples/sql_checks/README.md).
Продолжение после курса: [оконные функции](../postgresql/window-functions.md), [JOIN и NULL](../postgresql/joins-and-null.md).
