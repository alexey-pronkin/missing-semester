# JOIN и ловушки с NULL

Какие бывают соединения таблиц и где `NULL` незаметно ломает результат: `NOT IN`, условие в `WHERE` после `LEFT JOIN`,
`COUNT(*)` и размножение строк. Примеры проверены тестами в [test_joins_and_null.py](../examples/sql_checks/test_joins_and_null.py)
на схеме из [schema.sql](../examples/sql_checks/schema.sql) и вручную на PostgreSQL 17.

## Виды JOIN

| JOIN | Что вернёт | Типичная задача |
|---|---|---|
| `[INNER] JOIN` | только пары, где условие `ON` истинно | заказы с данными пользователя |
| `LEFT [OUTER] JOIN` | все строки слева; справа `NULL`, если пары нет | все пользователи и их заказы, даже если заказов нет |
| `RIGHT [OUTER] JOIN` | то же, но сохраняется правая таблица | обычно переписываю в `LEFT JOIN`, поменяв таблицы местами |
| `FULL [OUTER] JOIN` | все строки с обеих сторон | сверка двух источников: что есть только слева, только справа |
| `CROSS JOIN` | все комбинации (декартово произведение) | сетка «дата × товар» для отчёта без пропусков |
| `JOIN LATERAL` | подзапрос справа видит колонки строки слева | «последние 3 заказа каждого пользователя» с `LIMIT` |
| self-join | таблица соединяется сама с собой | сотрудник и его руководитель |

Отдельно стоят полусоединение (semi-join, «есть ли пара») — `EXISTS` / `IN`, и антисоединение (anti-join, «нет пары») —
`NOT EXISTS` / `LEFT JOIN ... WHERE right.id IS NULL`. Они не размножают строки левой таблицы.

```sql
-- все пользователи и число их заказов, включая тех, у кого заказов нет
SELECT u.user_id, COUNT(o.order_id) AS orders_count
FROM users AS u
LEFT JOIN orders AS o ON o.user_id = u.user_id
GROUP BY u.user_id;
```

`USING (user_id)` — сокращение для `ON a.user_id = b.user_id`, в результате колонка выводится один раз.
`NATURAL JOIN` соединяет по всем одноимённым колонкам; не использую его: новая колонка в таблице молча меняет условие.

## NULL в условии соединения

`NULL = NULL` даёт `NULL`, а не `TRUE`, поэтому строки с `NULL` в ключе не находят пары ни в каком JOIN.
В схеме примеров гостевой заказ 106 имеет `user_id = NULL`: в `INNER JOIN` с `users` его нет, в `FULL JOIN` он появляется
с `NULL` на месте пользователя. Если нужно считать два `NULL` равными, сравниваю через `IS NOT DISTINCT FROM`
(но такое условие хуже использует индексы).

## NOT IN и NULL

Задача: пользователи, у которых нет ни одного заказа. Правильный ответ — пользователь 5.

```sql
SELECT user_id FROM users
WHERE user_id NOT IN (SELECT user_id FROM orders);  -- пусто!
```

Почему: `x NOT IN (a, b, NULL)` раскрывается в `x <> a AND x <> b AND x <> NULL`. Последнее сравнение даёт `NULL`,
и всё выражение в лучшем случае `NULL`, а `WHERE` пропускает только `TRUE`. Один гостевой заказ с `user_id = NULL` обнуляет весь результат.

| Запрос | Результат | Комментарий |
|---|---|---|
| `NOT IN (SELECT user_id FROM orders)` | пусто | ловушка |
| `NOT IN (SELECT user_id FROM orders WHERE user_id IS NOT NULL)` | `5` | работает, но легко забыть |
| `NOT EXISTS (SELECT 1 FROM orders o WHERE o.user_id = u.user_id)` | `5` | рекомендуемый вариант |
| `LEFT JOIN orders o ... WHERE o.order_id IS NULL` | `5` | anti-join через JOIN |

```sql
SELECT u.user_id
FROM users AS u
WHERE NOT EXISTS (
    SELECT 1 FROM orders AS o WHERE o.user_id = u.user_id
);
```

> **Ловушка.** `NOT IN` с подзапросом по колонке, где допустим `NULL`, возвращает пустой результат. Пишу `NOT EXISTS`.
> Кроме корректности, PostgreSQL умеет превращать `NOT EXISTS` в hash anti join, а `NOT IN (подзапрос)` — нет:
> из-за семантики `NULL` он выполняется как фильтр по хешированному или, хуже, перебираемому подзапросу.
> На таблицах 100 тыс. × 300 тыс. строк PostgreSQL 17 выбрал для `NOT IN` план `Filter: NOT (ANY ...)` с `Materialize`
> (каждая строка слева сравнивается со всем подзапросом), а для `NOT EXISTS` — `Hash Right Anti Join`.

`IN` такой проблемы не имеет: `1 IN (1, NULL)` даёт `TRUE`, а для отсутствующего значения — `NULL`, что для `WHERE`
равносильно `FALSE`. То же со списком констант: `3 NOT IN (1, 2, NULL)` даёт `NULL`.

## Условие в ON или в WHERE у LEFT JOIN

Нужны все пользователи и число их заказов начиная со 2 сентября.

```sql
-- правильно: условие на правую таблицу в ON, пользователи без заказов остаются с нулём
SELECT u.user_id, COUNT(o.order_id)
FROM users AS u
LEFT JOIN orders AS o
       ON o.user_id = u.user_id AND o.creation_time >= '2022-09-02'
GROUP BY u.user_id;
-- 1 → 0, 2 → 1, 3 → 1, 4 → 1, 5 → 0

-- неправильно: WHERE отбрасывает строки, где o.creation_time IS NULL, и LEFT JOIN становится INNER
SELECT u.user_id, COUNT(o.order_id)
FROM users AS u
LEFT JOIN orders AS o ON o.user_id = u.user_id
WHERE o.creation_time >= '2022-09-02'
GROUP BY u.user_id;
-- 2 → 1, 3 → 1, 4 → 1
```

Правило: условия на **правую** таблицу `LEFT JOIN` пишу в `ON`, условия на **левую** — в `WHERE`.

## COUNT после LEFT JOIN

Для пользователя без заказов `LEFT JOIN` даёт одну строку с `NULL` справа. `COUNT(*)` посчитает её как 1,
`COUNT(o.order_id)` — как 0. Считаю всегда колонку правой таблицы, лучше ключ.

Аналогично `SUM(o.total)` для пользователя без заказов вернёт `NULL`, а не 0; оборачиваю в `COALESCE(SUM(...), 0)`.

## Размножение строк (fan-out)

Если соединить заказ с его позициями (`1:N`), строка заказа повторится столько раз, сколько у него позиций.
`SUM(orders.delivery_fee)` после такого JOIN посчитает доставку несколько раз. Варианты:

- сначала агрегировать «многую» сторону в подзапросе или CTE, потом соединять (`1:1`);
- считать по «одной» стороне в отдельном запросе;
- `COUNT(DISTINCT ...)` спасает для подсчётов, но не для сумм.

Быстрая проверка: число строк после JOIN должно совпадать с ожиданием (`SELECT count(*)` до и после).

## Источники

- [PostgreSQL: Joined Tables](https://www.postgresql.org/docs/current/queries-table-expressions.html#QUERIES-JOIN)
- [PostgreSQL: Subquery Expressions (IN, NOT IN, EXISTS)](https://www.postgresql.org/docs/current/functions-subquery.html)
- [PostgreSQL Wiki: Don't Do This — Don't use NOT IN](https://wiki.postgresql.org/wiki/Don%27t_Do_This#Don.27t_use_NOT_IN)
- [PostgreSQL: Comparison Predicates (IS DISTINCT FROM)](https://www.postgresql.org/docs/current/functions-comparison.html)
