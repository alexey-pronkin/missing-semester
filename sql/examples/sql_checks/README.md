# sql_checks: проверяемые SQL-запросы

Маленькая схема в духе «Симулятора SQL» ([schema.sql](schema.sql): `users`, `categories`, `products`, `orders`, `user_actions`)
и тесты, которые гоняют запросы через DuckDB в памяти. Сервер PostgreSQL для запуска не нужен.

```bash
uv run --no-project --with duckdb --with pytest pytest -q -p no:cacheprovider
```

| Файл | Что показывает |
|---|---|
| [test_group_by_having.py](test_group_by_having.py) | `GROUP BY` по алиасу и по выражению, `HAVING`, `FILTER`, `COUNT(*)` против `COUNT(col)`, алиас, совпавший с именем колонки |
| [test_window_functions.py](test_window_functions.py) | `ROW_NUMBER` / `RANK` / `DENSE_RANK`, топ-1 в группе, `LAG` / `LEAD`, нарастающий итог, рамка `RANGE` против `ROWS`, ловушка `LAST_VALUE`, скользящее среднее |
| [test_cte.py](test_cte.py) | `WITH`, рекурсивные CTE: дерево категорий, поддерево, календарь с заполнением пропусков |
| [test_joins_and_null.py](test_joins_and_null.py) | `NOT IN` с `NULL` против `NOT EXISTS` и anti-join, условие в `ON` против `WHERE` у `LEFT JOIN`, `BETWEEN` по времени |
| [test_duckdb_vs_postgres.py](test_duckdb_vs_postgres.py) | Где DuckDB расходится с PostgreSQL |

## DuckDB и PostgreSQL

Запросы из первых четырёх файлов я прогнал и в PostgreSQL 17.12 (DuckDB 2.0.1): результаты совпали строка в строку.
Совместимы, в частности, оконные функции и рамки окна, `WITH RECURSIVE`, `FILTER (WHERE ...)`, `unnest`, `array_length`,
логика `NULL` в `IN` / `NOT IN`, `IS DISTINCT FROM`, `GROUP BY` по алиасу и правило «колонка важнее алиаса».

Отличия, которые встретились и зафиксированы тестами в [test_duckdb_vs_postgres.py](test_duckdb_vs_postgres.py):

| Что | PostgreSQL | DuckDB |
|---|---|---|
| `5 / 2` | `2` (деление целых) | `2.5`; деление целых — `5 // 2` |
| `ROUND(1 / 3::DECIMAL, 2)` | `numeric` | `DOUBLE` |
| Алиас из `SELECT` в `HAVING` / `WHERE` | ошибка `column ... does not exist` | работает |
| `COALESCE(NULL, 25, 'текст')` | ошибка: аргументы приводятся к одному типу | `25` |
| `array_length` пустого массива | `NULL` (а `cardinality` даёт `0`) | `0` |
| `QUALIFY` | нет | есть |

Поэтому тесты не опираются на эти отличия: где тип результата разный (`numeric` против `DOUBLE`), сравниваю как `float`.

Заметки, к которым относятся примеры: [оконные функции](../../postgresql/window-functions.md),
[JOIN и NULL](../../postgresql/joins-and-null.md), [уроки «Симулятора SQL»](../../simulator-sql/README.md).
