# PostgreSQL

Заметки по PostgreSQL для backend-разработки. Планы запросов и сценарии с транзакциями проверял на PostgreSQL 17.12.

| Тема | О чём |
|---|---|
| [Основы](basics.md) | `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`, `DELETE` по официальному туториалу |
| [JOIN и NULL](joins-and-null.md) | виды JOIN, semi- и anti-join, `NOT IN` с `NULL`, условие в `ON` против `WHERE`, `COUNT` после `LEFT JOIN` |
| [Оконные функции](window-functions.md) | ранжирование, топ-N в группе, `LAG` / `LEAD`, нарастающий итог, рамки окна, ловушка `LAST_VALUE` |
| [Индексы и EXPLAIN ANALYZE](indexes-and-explain.md) | чтение плана, B-tree, порядок колонок, частичные, `INCLUDE`, по выражению, GIN, причины `Seq Scan` |
| [Транзакции и уровни изоляции](transactions-and-isolation.md) | MVCC, таблица аномалий, Read Committed / Repeatable Read / Serializable в PG, lost update, `SKIP LOCKED` |
| [Шпаргалка PostgreSQL 15 (PDF)](postgresql-15-A4.pdf) | синтаксис и функции на одном листе |

Основы синтаксиса — в конспектах [«Симулятора SQL»](../simulator-sql/README.md), проверяемые примеры — в [sql_checks](../examples/sql_checks/README.md).
