# Оконные функции

Оконная функция считает значение по набору строк, связанных с текущей, но, в отличие от `GROUP BY`, не схлопывает строки.
Это основной инструмент для рейтингов, «топ-N в группе», сравнения с предыдущей строкой и нарастающих итогов.
Все примеры ниже проверены тестами в [test_window_functions.py](../examples/sql_checks/test_window_functions.py)
и вручную на PostgreSQL 17.

## Синтаксис

```sql
функция(...) OVER (
    PARTITION BY ...   -- на какие независимые группы делить строки (необязательно)
    ORDER BY ...       -- порядок строк внутри группы (необязательно)
    ROWS | RANGE | GROUPS BETWEEN ... AND ...  -- рамка окна (необязательно)
)
```

- Без `PARTITION BY` окно — весь результат запроса.
- Окно можно объявить один раз и переиспользовать: `... OVER w ... WINDOW w AS (PARTITION BY user_id ORDER BY creation_time)`.
- Оконные функции вычисляются после `WHERE`, `GROUP BY` и `HAVING`, но до `DISTINCT`, `ORDER BY` и `LIMIT`
  (см. [порядок выполнения](../simulator-sql/05-subqueries-cte.md#порядок-выполнения-запроса)).
  Поэтому их нельзя писать в `WHERE` и `GROUP BY`, а агрегат по группе внутри окна — можно: `SUM(COUNT(*)) OVER ()`.

## GROUP BY и окно

```sql
-- одна строка на категорию
SELECT category_id, SUM(price) FROM products GROUP BY category_id;

-- все товары остаются, у каждого — доля в своей категории
SELECT product_id,
       ROUND(100 * price / SUM(price) OVER (PARTITION BY category_id), 1) AS pct
FROM products;
```

## Ранжирование: ROW_NUMBER, RANK, DENSE_RANK

Разница видна только на одинаковых значениях. Цены: 800, 300, 120, 120, 80, 45.

```sql
SELECT product_id, price,
       ROW_NUMBER() OVER (ORDER BY price DESC, product_id) AS rn,
       RANK()       OVER (ORDER BY price DESC)             AS rnk,
       DENSE_RANK() OVER (ORDER BY price DESC)             AS dense_rnk
FROM products;
```

| price | ROW_NUMBER | RANK | DENSE_RANK |
|---|---|---|---|
| 800 | 1 | 1 | 1 |
| 300 | 2 | 2 | 2 |
| 120 | 3 | 3 | 3 |
| 120 | 4 | 3 | 3 |
| 80 | 5 | 5 | 4 |
| 45 | 6 | 6 | 5 |

| Функция | Ничья | Когда использовать |
|---|---|---|
| `ROW_NUMBER()` | разные номера, порядок среди равных случайный | топ-1 в группе, дедупликация, пагинация |
| `RANK()` | одинаковый номер, дальше пропуск | «места» в соревновании |
| `DENSE_RANK()` | одинаковый номер, без пропусков | «N-я по величине цена» |

> **Ловушка.** Если в `ORDER BY` у `ROW_NUMBER` есть ничьи, номер среди равных строк недетерминирован и может меняться
> от запуска к запуску. Добавляю в конец уникальную колонку: `ORDER BY price DESC, product_id`.

Ещё есть `NTILE(n)` — разбить строки на `n` примерно равных корзин, и `PERCENT_RANK()` / `CUME_DIST()` — относительный ранг.

## Топ-N в группе

Самый частый практический приём. Оконную функцию нельзя писать в `WHERE`, поэтому нумерую в подзапросе и фильтрую снаружи:

```sql
SELECT category_id, product_id, name
FROM (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY category_id ORDER BY price DESC) AS rn
    FROM products
) AS ranked
WHERE rn = 1;
```

Тот же приём убирает дубликаты: оставить последнюю версию каждой записи — `PARTITION BY ключ ORDER BY updated_at DESC`, `rn = 1`.
В PostgreSQL для топ-1 есть и короткий вариант `SELECT DISTINCT ON (category_id) * FROM products ORDER BY category_id, price DESC`.
В DuckDB есть `QUALIFY rn = 1`, в PostgreSQL его нет.

## LAG и LEAD

`LAG(x, n, default)` берёт значение из строки на `n` позиций раньше (по умолчанию `n = 1`), `LEAD` — позже.
Время между заказами пользователя:

```sql
SELECT order_id,
       LAG(order_id)  OVER w AS prev_order,
       LEAD(order_id) OVER w AS next_order,
       creation_time - LAG(creation_time) OVER w AS since_prev
FROM orders
WHERE user_id = 1
WINDOW w AS (PARTITION BY user_id ORDER BY creation_time);
```

| order_id | prev_order | next_order | since_prev |
|---|---|---|---|
| 101 | NULL | 102 | NULL |
| 102 | 101 | 104 | 2 days 02:00:00 |
| 104 | 102 | NULL | 5 days 06:00:00 |

У первой строки группы предыдущей нет, поэтому `NULL`; третий аргумент задаёт замену: `LAG(total, 1, 0)`.

## Нарастающий итог и рамка окна

Агрегат с `ORDER BY` внутри `OVER` становится накопительным. Здесь `order_totals` — CTE со стоимостью каждого заказа,
его определение есть в тесте (`ORDER_TOTALS_CTE`):

```sql
SELECT order_id, total,
       SUM(total) OVER (ORDER BY creation_time) AS running_total
FROM order_totals;
```

Рамка (frame) — подмножество строк окна, по которым считается агрегат для текущей строки.

| Режим | Единица | Пример |
|---|---|---|
| `ROWS` | физические строки | `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` — текущая и две предыдущие |
| `RANGE` | значения ключа сортировки; равные (peers) идут вместе | `RANGE BETWEEN INTERVAL '7 days' PRECEDING AND CURRENT ROW` |
| `GROUPS` | группы равных значений | `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` |

Рамка по умолчанию:

- без `ORDER BY` — всё окно целиком;
- с `ORDER BY` — `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, то есть от начала до текущей строки **и всех равных ей**.

> **Ловушка.** Из-за `RANGE` по умолчанию строки с одинаковым ключом сортировки получают одинаковый нарастающий итог.
> Цены 45, 80, 120, 120: `SUM(price) OVER (ORDER BY price)` даёт 45, 125, 365, 365, а не 45, 125, 245, 365.
> Если нужен итог «по строкам», пишу `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` и делаю сортировку уникальной.

> **Ловушка.** `LAST_VALUE(x) OVER (ORDER BY ...)` возвращает значение текущей строки, а не последней в группе:
> рамка по умолчанию заканчивается на текущей строке. Нужна полная рамка
> `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`, или проще — `FIRST_VALUE` с обратной сортировкой.

Скользящее среднее по трём последним заказам:

```sql
SELECT order_id,
       AVG(total) OVER (ORDER BY creation_time
                        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS avg_3
FROM order_totals;
```

## Производительность

- Каждое уникальное окно требует сортировки по `PARTITION BY` + `ORDER BY`. Одинаковые окна PostgreSQL считает за одну сортировку,
  поэтому общие окна лучше объявлять через `WINDOW w AS (...)`.
- Индекс по `(partition_col, order_col)` позволяет обойтись без сортировки (см. [индексы](indexes-and-explain.md)).
- «Топ-1 в группе» на больших таблицах иногда быстрее через `DISTINCT ON` или `LATERAL` с `LIMIT 1` по индексу; проверяю `EXPLAIN ANALYZE`.

## Источники

- [PostgreSQL: Window Functions (tutorial)](https://www.postgresql.org/docs/current/tutorial-window.html)
- [PostgreSQL: Window Function Calls (рамки окна)](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-WINDOW-FUNCTIONS)
- [PostgreSQL: Window Functions (список функций)](https://www.postgresql.org/docs/current/functions-window.html)
- [DuckDB: QUALIFY](https://duckdb.org/docs/stable/sql/query_syntax/qualify)
