# Урок 2. WHERE, LIKE, IN, BETWEEN, IS NULL

Конспект второго урока «Симулятора SQL»: фильтрация строк в `WHERE`, поиск по шаблону, списки и диапазоны,
работа с `NULL` и датами. Решения задач урока лежат в [p2.sql](p2.sql).

## WHERE

`WHERE` оставляет только строки, для которых условие равно `TRUE`. Строки, где условие `FALSE` или `NULL`, отбрасываются.

```sql
SELECT product_id, name, price
FROM products
WHERE price <= 100
ORDER BY price DESC;
```

## LIKE

`LIKE` проверяет строку на соответствие шаблону. В шаблоне есть два спецсимвола:

| Символ | Что означает |
|---|---|
| `_` | ровно один любой символ |
| `%` | любая последовательность символов, в том числе пустая |

```sql
SELECT 'karpov.courses' LIKE 'karpov%';         -- true
SELECT 'karpov.courses' LIKE 'karpov_';         -- false: после karpov больше одного символа
SELECT 'karpov.courses' LIKE '%karpov%';        -- true
SELECT 'karpov.courses' LIKE '_karpov%';        -- false: перед karpov нет символа
SELECT 'karpov.courses' LIKE '%.%';             -- true
SELECT 'karpov.courses' LIKE '_._';             -- false
SELECT 'karpov.courses' LIKE 'Karpov%';         -- false: LIKE чувствителен к регистру
SELECT 'karpov.courses' LIKE 'karpov.courses';  -- true: без спецсимволов это точное сравнение
```

`NOT LIKE` работает наоборот. Для поиска без учёта регистра в PostgreSQL есть `ILIKE`:
`'karpov.courses' ILIKE 'Karpov%'` даёт `true`. Чтобы найти сам символ `_` или `%`, его экранируют: `LIKE '%\_%'`.

Пример из задач: товары на букву «с», название которых состоит из одного слова.

```sql
SELECT product_id, name
FROM products
WHERE name LIKE 'с%' AND name NOT LIKE '% %';
```

> **Ловушка.** Обычный B-tree индекс не помогает `LIKE '%чай%'`, а для `LIKE 'чай%'` при не-C локали нужен индекс
> с `text_pattern_ops`. Подробнее в заметке про [индексы](../postgresql/indexes-and-explain.md).

## Колонка-константа

Чтобы во всех строках была одна и та же величина (например, размер скидки), достаточно написать значение в `SELECT` и дать ему имя:

```sql
SELECT product_id, name, price, '25%' AS discount, price * 0.75 AS price_discounted
FROM products
WHERE name LIKE '%чай%' AND price > 60 AND name != 'чайный гриб';
```

## IN и BETWEEN

`IN` проверяет, входит ли значение в список:

```sql
WHERE product_name IN ('product_1', 'product_2', 'product_3')
```

`BETWEEN` проверяет попадание в диапазон, обе границы включаются:

```sql
WHERE value BETWEEN 5 AND 10   -- то же, что value >= 5 AND value <= 10
```

С `NOT` получается обратное условие: `NOT IN (...)`, `NOT BETWEEN 5 AND 10`.

> **Ловушка.** `NOT IN` со списком, в котором есть `NULL`, не вернёт ни одной строки: `3 NOT IN (1, 2, NULL)` даёт `NULL`, а не `TRUE`.
> Подробнее в заметке [JOIN и NULL](../postgresql/joins-and-null.md).

## BETWEEN с датой и временем

`BETWEEN` работает и для дат:

```sql
WHERE time BETWEEN '2022-11-10' AND '2022-12-10'
```

Но если колонка имеет тип `TIMESTAMP`, дата без времени превращается в полночь: `'2022-12-10'` означает `2022-12-10 00:00:00`.
Значит, все события 10 декабря позже полуночи в такой интервал не попадут, а событие ровно в `00:00:00` следующего дня
при границе `'2022-12-11'` попадёт.

Надёжнее полуоткрытый интервал: левая граница включается, правая — нет.

```sql
-- все события с 10 ноября по 10 декабря включительно
WHERE time >= '2022-11-10' AND time < '2022-12-11'
```

Так ошибиться на одну полночь нельзя. Проверено тестом `test_between_includes_midnight` в
[sql_checks](../examples/sql_checks/test_joins_and_null.py).

## IS NULL

`NULL` означает отсутствие информации. Это не значение, поэтому сравнение с ним через `=` даёт не `TRUE` и не `FALSE`, а `NULL`:

```sql
SELECT NULL = NULL;   -- NULL
SELECT NULL IS NULL;  -- true
SELECT 1 = NULL;      -- NULL
SELECT 1 IS NULL;     -- false
```

Поэтому для проверки на пропуски есть отдельные операторы:

```sql
WHERE birth_date IS NULL
WHERE birth_date IS NOT NULL
```

Если нужно сравнить два значения, считая `NULL` равными друг другу, использую `IS NOT DISTINCT FROM`:
`NULL IS NOT DISTINCT FROM NULL` даёт `true`.

## Дни недели и время

`DATE_PART('dow', time)` возвращает день недели: в PostgreSQL отсчёт идёт с воскресенья (`0`) до субботы (`6`).
Для недели с понедельника (`1`) по воскресенье (`7`) есть `'isodow'`.

Отмены заказов в августе 2022 года по средам с 12:00 до 15:59:

```sql
SELECT user_id, order_id, action, time
FROM user_actions
WHERE action = 'cancel_order'
  AND DATE_PART('month', time) = 8
  AND DATE_PART('year', time) = 2022
  AND DATE_PART('dow', time) = 3
  AND DATE_PART('hour', time) BETWEEN 12 AND 15
ORDER BY time DESC;
```

`DATE_PART('hour', time) BETWEEN 12 AND 15` захватывает всё с 12:00:00 до 15:59:59, потому что час 15 целиком входит в диапазон.

## Итоги

- `WHERE` оставляет только строки, где условие `TRUE`; `NULL` отбрасывается так же, как `FALSE`.
- `LIKE` чувствителен к регистру, `ILIKE` — нет.
- `BETWEEN` включает обе границы; для времени надёжнее `>= начало AND < конец`.
- `NULL` проверяют через `IS NULL`, а не через `=`.

## Источники

- [Симулятор SQL (karpov.courses)](https://karpov.courses/simulator-sql)
- [PostgreSQL: Pattern Matching (LIKE)](https://www.postgresql.org/docs/current/functions-matching.html)
- [PostgreSQL: Comparison Functions and Operators (BETWEEN, IS NULL, IS DISTINCT FROM)](https://www.postgresql.org/docs/current/functions-comparison.html)
- [PostgreSQL: Subquery Expressions (IN, NOT IN)](https://www.postgresql.org/docs/current/functions-subquery.html)
