# Урок 3. DISTINCT, агрегатные функции, array_length, AGE, FILTER

Конспект третьего урока «Симулятора SQL»: уникальные значения, агрегация всей таблицы, массивы, интервалы
и агрегатные выражения с фильтром. Решения задач урока лежат в [p3.sql](p3.sql).

## DISTINCT

`DISTINCT` сразу после `SELECT` убирает дубликаты:

```sql
SELECT DISTINCT user_id
FROM user_actions
ORDER BY user_id;
```

Если колонок несколько, уникальными становятся комбинации значений, а не каждая колонка по отдельности:

```sql
SELECT DISTINCT courier_id, order_id
FROM courier_actions;
```

## Агрегатные функции

Агрегатная функция обрабатывает набор строк и возвращает одно значение:

| Функция | Что считает |
|---|---|
| `COUNT()` | количество значений |
| `SUM()` | сумму |
| `AVG()` | среднее |
| `MAX()` | максимум |
| `MIN()` | минимум |

`SUM` и `AVG` имеют смысл только для чисел и интервалов, а `MAX` и `MIN` работают и для текста (по алфавиту), и для дат.
Все агрегатные функции, кроме `COUNT(*)`, пропускают `NULL`.

В одном запросе можно считать сразу несколько агрегатов, в том числе по разным колонкам:

```sql
SELECT MAX(price) AS max_price, MIN(price) AS min_price
FROM products;
```

### COUNT(*) и COUNT(column)

`COUNT(*)` считает все строки, `COUNT(column)` — только строки, где в колонке не `NULL`:

```sql
SELECT COUNT(*) FROM users;           -- все пользователи
SELECT COUNT(birth_date) FROM users;  -- только с датой рождения
```

### DISTINCT внутри агрегата

С `DISTINCT` агрегат считается по уникальным значениям. Чаще всего это `COUNT(DISTINCT ...)`: уникальные пользователи, уникальные заказы.

```sql
SELECT COUNT(DISTINCT user_id)  AS unique_users,
       COUNT(DISTINCT order_id) AS unique_orders,
       ROUND(COUNT(DISTINCT order_id) / COUNT(DISTINCT user_id)::DECIMAL, 2) AS orders_per_user
FROM user_actions;
```

> **Ловушка.** `COUNT` возвращает целое число, а деление целых в PostgreSQL целочисленное. Без `::DECIMAL` у одного
> из операндов `orders_per_user` округлится вниз до целого. Здесь `::` применяется только к знаменателю, потому что
> у него приоритет выше, чем у `/`; этого достаточно.

### Агрегат по части строк

`WHERE` выполняется до агрегации: сначала отбираются строки, потом считается агрегат по оставшимся.

```sql
SELECT COUNT(courier_id) AS couriers_count
FROM couriers
WHERE sex = 'female';
```

Аргументом агрегата может быть любое выражение, в том числе `CASE` или другая функция:

```sql
SELECT SUM(CASE
               WHEN name = 'сухарики' THEN price * 3
               WHEN name = 'чипсы' THEN price * 2
               WHEN name = 'энергетический напиток' THEN price
           END) AS order_price
FROM products;
```

Для остальных товаров `CASE` вернёт `NULL`, а `SUM` его пропустит.

## Массивы: array_length

В таблице `orders` состав заказа хранится массивом `product_ids`. Длину массива возвращает `array_length(array, dimension)`:

```sql
SELECT array_length(ARRAY[1, 2, 3], 1);  -- 3
```

Второй аргумент — номер измерения. У обычного списка оно одно. У двумерного массива первое измерение — число «строк»,
второе — число элементов в каждой из них:

```sql
SELECT array_length(ARRAY[[1, 2], [3, 4], [5, 6]], 1);  -- 3
SELECT array_length(ARRAY[[1, 2], [3, 4], [5, 6]], 2);  -- 2
```

> **Ловушка.** Для пустого массива `array_length(..., 1)` возвращает `NULL`, а не `0`. Если пустые массивы возможны,
> использую `cardinality(product_ids)`: она возвращает общее число элементов и `0` для пустого массива.

## Дата и время: AGE и интервалы

`AGE(a, b)` вычитает `b` из `a` и возвращает `INTERVAL` в годах, месяцах и днях:

```sql
SELECT AGE('2022-12-12', '2021-11-10');  -- 1 year 1 mon 2 days
```

С одним аргументом вычитание идёт из `current_date` (полночь сегодняшнего дня), поэтому эти два запроса дают одно и то же:

```sql
SELECT AGE(TIMESTAMP '2021-11-10');
SELECT AGE(current_date, '2021-11-10');
```

Redash показывает интервал как число дней, например `397 days, 0:00:00`. Чтобы увидеть годы, месяцы и дни, привожу результат к тексту:

```sql
SELECT AGE(current_date, '2021-11-10')::VARCHAR;
```

Возраст самого молодого курьера-мужчины: самый молодой — тот, у кого самая поздняя дата рождения.

```sql
SELECT AGE(current_date, MAX(birth_date))::VARCHAR AS min_age
FROM couriers
WHERE sex = 'male';
```

## Агрегатные выражения с FILTER

`FILTER (WHERE ...)` после агрегата передаёт ему только строки, где условие истинно:

```sql
SELECT AVG(column_1) FILTER (WHERE column_2 > 100)
FROM table_name;
```

Это как `WHERE`, только для одного агрегата, а не для всего запроса. Поэтому в одном запросе можно посчитать
несколько величин по разным условиям. Например, сколько пользователей ни разу не отменяли заказ:

```sql
SELECT COUNT(DISTINCT user_id)
     - COUNT(DISTINCT user_id) FILTER (WHERE action = 'cancel_order') AS users_count
FROM user_actions;
```

Без `FILTER` то же самое пишут через `CASE` внутри агрегата: `COUNT(DISTINCT CASE WHEN action = 'cancel_order' THEN user_id END)`.
Запрос проверен тестом `test_filter_clause` в [sql_checks](../examples/sql_checks/test_group_by_having.py).

## Итоги

- `DISTINCT` убирает дубликаты строк или комбинаций колонок.
- Агрегаты, кроме `COUNT(*)`, пропускают `NULL`; `COUNT(DISTINCT ...)` считает уникальные значения.
- При делении целых нужно привести одно из чисел к `DECIMAL`.
- `array_length` пустого массива — `NULL`, `cardinality` — `0`.
- `AGE` возвращает интервал; `::VARCHAR` показывает его в годах, месяцах и днях.
- `FILTER (WHERE ...)` задаёт условие для отдельного агрегата.

## Источники

- [Симулятор SQL (karpov.courses)](https://karpov.courses/simulator-sql)
- [PostgreSQL: Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html)
- [PostgreSQL: Aggregate Expressions (FILTER)](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-AGGREGATES)
- [PostgreSQL: Array Functions and Operators](https://www.postgresql.org/docs/current/functions-array.html)
- [PostgreSQL: Date/Time Functions (AGE)](https://www.postgresql.org/docs/current/functions-datetime.html)
- [Stack Overflow: Division not giving my answer in PostgreSQL](https://stackoverflow.com/questions/34504497/division-not-giving-my-answer-in-postgresql)
