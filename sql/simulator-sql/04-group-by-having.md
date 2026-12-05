# Урок 4. GROUP BY, HAVING, DATE_TRUNC

Конспект четвёртого урока «Симулятора SQL»: группировка, фильтрация групп и агрегатные выражения внутри групп.
Решения задач урока лежат в [p4.sql](p4.sql).

## Как работает GROUP BY

1. Строки с одинаковыми значениями в колонках из `GROUP BY` объединяются в группы. В группе может быть и одна строка.
2. К каждой группе применяются агрегатные функции, например `SUM()` по какой-то колонке.
3. В результат попадает одна строка на группу: значения колонок группировки и результаты агрегатов.

```sql
SELECT column_1, SUM(column_2)
FROM table_name
GROUP BY column_1;
```

Важные уточнения:

- Группировка выполняется после `WHERE`: сначала отбрасываются лишние строки, потом остальные группируются.
- К группам можно применить сразу несколько агрегатов, в том числе по разным колонкам.
- Группировать можно по выражению, а в PostgreSQL можно сослаться на алиас из `SELECT`. Эти два запроса эквивалентны:

```sql
SELECT DATE(column_1) AS day, SUM(column_2)
FROM table_name
GROUP BY DATE(column_1);

SELECT DATE(column_1) AS day, SUM(column_2)
FROM table_name
GROUP BY day;
```

> **Ловушка.** Если алиас совпадает с именем исходной колонки, `GROUP BY` берёт колонку, а не алиас.
> `SELECT DATE(time) AS time ... GROUP BY time` сгруппирует по полному времени, и строки за один день не схлопнутся.
> Даю алиасу другое имя (`day`). Проверено тестом `test_alias_shadowed_by_column` в
> [sql_checks](../examples/sql_checks/test_group_by_having.py).

- Агрегат после группировки не обязателен. Без него запрос вернёт уникальные значения, как `DISTINCT`. Это частый вопрос
  на собеседованиях: «как ещё получить уникальные значения?»

```sql
SELECT user_id FROM user_actions GROUP BY user_id;
SELECT DISTINCT user_id FROM user_actions;
```

## Что можно писать в SELECT при группировке

Каждая колонка в `SELECT`, которая не внутри агрегата, должна быть в `GROUP BY`, иначе PostgreSQL вернёт ошибку:

```sql
-- ошибка: column_2 нет в GROUP BY и она не в агрегате
SELECT column_1, column_2, SUM(column_3)
FROM table_name
GROUP BY column_1;
```

Обратное не обязательно: колонку из `GROUP BY` можно не выводить.

```sql
SELECT SUM(column_2)
FROM table_name
GROUP BY column_1;
```

Исключение: если в `GROUP BY` есть первичный ключ таблицы, остальные колонки этой таблицы можно выводить без агрегата,
потому что они однозначно определяются ключом (функциональная зависимость, PostgreSQL 9.1+).

Вместо имён колонок в `GROUP BY` и `ORDER BY` можно писать их номера в `SELECT`:

```sql
SELECT column_1, column_2, SUM(column_3)
FROM table_name
GROUP BY 1, 2
ORDER BY 1, 2;
```

Это удобно для быстрых запросов, но при изменении списка `SELECT` номера легко перепутать.

## DATE_TRUNC

`DATE_TRUNC(part, value)` обрезает время до заданной точности: `'year'`, `'month'`, `'day'`, `'hour'` и т. д.
Все более мелкие части обнуляются (день и месяц становятся единицей). Это не округление, как `ROUND`, а отбрасывание:
`08:55` при обрезке до часа даёт `08:00`, а не `09:00`.

```sql
SELECT DATE_TRUNC('month', TIMESTAMP '2022-01-12 08:55:30');  -- 2022-01-01 00:00:00
SELECT DATE_TRUNC('day',   TIMESTAMP '2022-01-12 08:55:30');  -- 2022-01-12 00:00:00
SELECT DATE_TRUNC('hour',  TIMESTAMP '2022-01-12 08:55:30');  -- 2022-01-12 08:00:00
```

Результат — `TIMESTAMP` (или `INTERVAL`, если обрезался интервал). Redash показывает даты в своём формате, например `01/01/22 00:00`.

Число созданных и отменённых заказов по месяцам:

```sql
SELECT DATE_TRUNC('month', time) AS month, action, COUNT(order_id) AS orders_count
FROM user_actions
GROUP BY month, action
ORDER BY month, action;
```

## HAVING

`HAVING` фильтрует уже готовые группы, поэтому в нём можно использовать агрегаты, а в `WHERE` нельзя.

В PostgreSQL в `HAVING` нельзя ссылаться на алиасы из `SELECT`: `SELECT` выполняется позже. Агрегат приходится повторить:

```sql
-- ошибка: column "new_column" does not exist
SELECT column_1, SUM(column_2) AS new_column
FROM table_name
GROUP BY column_1
HAVING new_column = 10;

-- работает
SELECT column_1, SUM(column_2) AS new_column
FROM table_name
GROUP BY column_1
HAVING SUM(column_2) = 10;
```

В DuckDB первый вариант работает; это одно из отличий, собранных в [sql_checks](../examples/sql_checks/README.md#duckdb-и-postgresql).

Пример из задач: пользователи, у которых последний заказ создан до 8 сентября 2022 года.

```sql
SELECT user_id
FROM user_actions
WHERE action = 'create_order'
GROUP BY user_id
HAVING MAX(time) < '2022-09-08'
ORDER BY user_id;
```

## FILTER внутри групп

Агрегатное выражение с `FILTER` из [урока 3](03-distinct-aggregates-filter.md#агрегатные-выражения-с-filter) работает
и для каждой группы отдельно:

```sql
SELECT column_1, AVG(column_2) FILTER (WHERE column_3 > 100)
FROM table_name
GROUP BY column_1;
```

Доля отменённых заказов по пользователям:

```sql
SELECT user_id,
       ROUND(COUNT(action) FILTER (WHERE action = 'cancel_order')
             / COUNT(DISTINCT order_id)::DECIMAL, 2) AS cancel_rate
FROM user_actions
GROUP BY user_id
ORDER BY user_id;
```

## Итоги

- `GROUP BY` выполняется после `WHERE`; неагрегированные колонки `SELECT` должны быть в `GROUP BY`.
- В `GROUP BY` можно ссылаться на алиас, но колонка с тем же именем имеет приоритет.
- `DATE_TRUNC` обрезает время, а не округляет.
- `HAVING` фильтрует группы; алиасы из `SELECT` в нём в PostgreSQL не видны.

## Источники

- [Симулятор SQL (karpov.courses)](https://karpov.courses/simulator-sql)
- [PostgreSQL: The GROUP BY and HAVING Clauses](https://www.postgresql.org/docs/current/queries-table-expressions.html#QUERIES-GROUP)
- [PostgreSQL: SELECT (GROUP BY, функциональная зависимость)](https://www.postgresql.org/docs/current/sql-select.html#SQL-GROUPBY)
- [PostgreSQL: DATE_TRUNC](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-TRUNC)
