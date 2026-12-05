# SQL

SQL и PostgreSQL: конспект курса «Симулятор SQL» с решёнными задачами и заметки о том, что нужно backend-разработчику
сверх курса — оконные функции, индексы, транзакции, JOIN и ловушки с `NULL`. Запросы из заметок проверяются тестами в [examples](examples).

## PostgreSQL

| Тема | О чём |
|---|---|
| [Основы](postgresql/basics.md) | `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`, `DELETE` по официальному туториалу |
| [JOIN и NULL](postgresql/joins-and-null.md) | виды JOIN, `NOT IN` с `NULL`, условие в `ON` против `WHERE`, размножение строк |
| [Оконные функции](postgresql/window-functions.md) | `ROW_NUMBER` / `RANK`, топ-N в группе, `LAG` / `LEAD`, нарастающий итог, рамки `ROWS` / `RANGE` |
| [Индексы и EXPLAIN ANALYZE](postgresql/indexes-and-explain.md) | B-tree, порядок колонок, частичные и покрывающие индексы, GIN, когда индекс не используется |
| [Транзакции и уровни изоляции](postgresql/transactions-and-isolation.md) | аномалии, особенности PostgreSQL, `FOR UPDATE`, очередь на `SKIP LOCKED` |
| [Шпаргалка PostgreSQL 15 (PDF)](postgresql/postgresql-15-A4.pdf) | всё на одном листе A4 |

## Симулятор SQL

Конспекты уроков курса [«Симулятор SQL»](https://karpov.courses/simulator-sql) и мои решения задач: [simulator-sql](simulator-sql/README.md).

## Примеры

| Пример | Что проверяет |
|---|---|
| [sql_checks](examples/sql_checks/README.md) | оконные функции, CTE и рекурсивные CTE, `FILTER`, `NOT IN` против `NOT EXISTS`, `GROUP BY` / `HAVING` на DuckDB; отличия DuckDB от PostgreSQL |
