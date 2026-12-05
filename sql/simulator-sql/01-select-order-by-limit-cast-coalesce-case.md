# Урок 1. SELECT, ORDER BY, LIMIT, CAST, COALESCE, CONCAT, CASE

Конспект первого урока «Симулятора SQL»: из чего состоит запрос, как сортировать и ограничивать выборку,
приводить типы, обрабатывать `NULL` и писать условия через `CASE`. Решения задач урока лежат в [p1.sql](p1.sql).
Всё ниже относится к PostgreSQL; результаты проверял на PostgreSQL 17.

## Порядок частей запроса

Части запроса пишутся строго в таком порядке, иначе будет синтаксическая ошибка:

```sql
SELECT    -- какие поля попадут в результат
FROM      -- откуда берём данные
WHERE     -- фильтрация строк
GROUP BY  -- группировка
HAVING    -- фильтрация после группировки
ORDER BY  -- сортировка результата
LIMIT     -- сколько строк вывести
```

Выполняются они в другом порядке, об этом в [уроке 5](05-subqueries-cte.md#порядок-выполнения-запроса).

```sql
SELECT * FROM courier_actions LIMIT 10;
SELECT * FROM courier_actions ORDER BY courier_id LIMIT 10;
```

## ORDER BY

Сортировать можно сразу по нескольким колонкам: перечисляю их через запятую, у каждой своё направление.
По умолчанию сортировка по возрастанию (`ASC`), для убывания нужно явно написать `DESC`:

```sql
SELECT column_1, column_2
FROM table_name
ORDER BY column_1 DESC, column_2;  -- сначала по первой колонке по убыванию,
                                   -- при равенстве — по второй по возрастанию
```

> **Ловушка.** В PostgreSQL `NULL` при сортировке считается больше любого значения: при `ASC` такие строки идут в конце,
> при `DESC` — в начале. Если нужно иначе, пишу явно: `ORDER BY birth_date DESC NULLS LAST`.

## LIMIT

`LIMIT n` ограничивает число строк в результате. Если строк меньше `n`, вернутся все.
`LIMIT` выполняется после `ORDER BY` и обрезает уже отсортированный результат.

```sql
SELECT name, price
FROM products
ORDER BY price DESC
LIMIT 5;
```

> **Ловушка.** Без `ORDER BY` порядок строк не гарантирован, поэтому `LIMIT 10` без сортировки возвращает
> «какие-то» 10 строк, и от запуска к запуску они могут меняться.

## Алиасы

Колонке результата можно дать другое имя через `AS`; ключевое слово можно опустить:

```sql
SELECT name AS product_name, price product_price
FROM products;
```

## Приведение типов: CAST и ::

Тип колонки в результате можно поменять, не трогая саму таблицу. `CAST` — стандартный SQL, `::` — сокращение PostgreSQL:

```sql
SELECT CAST(price AS VARCHAR) FROM products;
SELECT price::VARCHAR FROM products;
```

В Redash тип данных показан справа от названия колонки. Обзор типов: [PostgreSQL Data Types](https://www.postgresql.org/docs/current/datatype.html).

## Дата и время: DATE_PART

`DATE_PART(part, value)` достаёт из даты или времени одну часть: `'year'`, `'month'`, `'day'`, `'hour'`, `'dow'` и т. д.

```sql
SELECT DATE_PART('day', TIMESTAMP '2022-01-12');  -- 12
```

`DATE_PART` возвращает `double precision`. Стандартный аналог — `EXTRACT(day FROM ...)`, с PostgreSQL 14 он возвращает `numeric`.

## NULL и COALESCE

В колонке `birth_date` таблицы `couriers` есть пропуски — значения `NULL`. Функция от `NULL` обычно тоже даёт `NULL`,
поэтому `DATE_PART('year', birth_date)` для таких курьеров пустой.

`COALESCE` возвращает первый аргумент, который не `NULL`:

```sql
SELECT COALESCE(NULL, 'I am not NULL', 'second');  -- 'I am not NULL'
SELECT COALESCE(NULL, 25, 30);                      -- 25
```

Чтобы заполнить пропуски, передаю колонку и значение-заглушку:

```sql
SELECT COALESCE(column_name, 'filler value')
FROM table_name;
```

> **Ловушка.** Все аргументы `COALESCE` должны приводиться к одному типу. `COALESCE(NULL, 25, 'I am not NULL')`
> в PostgreSQL падает с ошибкой `invalid input syntax for type integer: "I am not NULL"`. Поэтому в задаче про год рождения
> год сначала приводится к `VARCHAR`: `COALESCE(DATE_PART('year', birth_date)::VARCHAR, 'unknown')`.

## Строки: CONCAT

`CONCAT` склеивает аргументы в одну строку; аргументы не обязаны быть строками, достаточно, чтобы они приводились к тексту:

```sql
SELECT CONCAT('SQL', ' ', 'Simulator ', 2022);  -- 'SQL Simulator 2022'
```

`CONCAT` пропускает `NULL`, а оператор `||` с `NULL` даёт `NULL`:

```sql
SELECT CONCAT('a', NULL, 'b');  -- 'ab'
SELECT 'a' || NULL || 'b';      -- NULL
```

Другие функции: [String Functions and Operators](https://www.postgresql.org/docs/current/functions-string.html).

## Арифметика и ROUND

| Оператор | Что делает | Пример | Результат |
|---|---|---|---|
| `+` | сложение | `2 + 3` | `5` |
| `-` | вычитание | `2 - 3` | `-1` |
| `*` | умножение | `2 * 3` | `6` |
| `/` | деление | `4 / 2` | `2` |
| `%` | остаток от деления | `5 % 4` | `1` |
| `^` | возведение в степень | `2 ^ 3` | `8` |

Например, перевести 6200 рублей в доллары по курсу 62 рубля за доллар: `SELECT 6200 / 62` даёт `100`.

> **Ловушка.** Деление целого на целое в PostgreSQL целочисленное: `5 / 2` даёт `2`. Чтобы получить `2.5`,
> одно из чисел привожу к `DECIMAL` или пишу дробью: `5 / 2::DECIMAL`, `5 / 2.0`.

`ROUND(value, n)` округляет до `n` знаков после точки; без второго аргумента — до целого, тип при этом не меняется:

```sql
SELECT ROUND(100.5454, 2);  -- 100.55
SELECT ROUND(100.551, 1);   -- 100.6
SELECT ROUND(100.5511);     -- 101 (тип по-прежнему numeric)
```

Redash добавляет своё форматирование, поэтому `100.6` он может показать как `100.60`; формат меняется в Edit Visualization.
Другие функции: [Mathematical Functions and Operators](https://www.postgresql.org/docs/current/functions-math.html).

## CASE

`CASE` — условное выражение, им удобно, например, поднять цену только на дорогие товары:

```sql
CASE
    WHEN logical_expression_1 THEN expression_1
    WHEN logical_expression_2 THEN expression_2
    ...
    ELSE expression_else
END AS case_example
```

Как он работает:

1. Условия `WHEN` проверяются сверху вниз. Как только одно оказалось `TRUE`, возвращается выражение после его `THEN`, дальше проверка не идёт.
2. Если ни одно условие не выполнилось, возвращается выражение после `ELSE`.
3. `ELSE` можно не писать, тогда в этом случае вернётся `NULL`.
4. `END` обязателен; алиас после него — нет.

Разбиваю товары на категории «мясо», «рыба» и «другое». Всё, что не попало в первые два списка (например, «телятина»), окажется в «другом»:

```sql
SELECT name,
       CASE
           WHEN name IN ('свинина', 'баранина', 'курица') THEN 'мясо'
           WHEN name IN ('треска', 'форель', 'окунь') THEN 'рыба'
           ELSE 'другое'
       END AS category
FROM products;
```

## Логические выражения и трёхзначная логика

Операторы сравнения: `=`, `<>` или `!=`, `<`, `>`, `<=`, `>=`. Результат сравнения — `TRUE`, `FALSE` или `NULL`
(если хотя бы одно из значений `NULL`). Логические операции `AND`, `OR`, `NOT` работают с этими тремя состояниями так:

| a | b | a AND b | a OR b |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | NULL | NULL | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | NULL | FALSE | NULL |
| NULL | NULL | NULL | NULL |

| a | NOT a |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| NULL | NULL |

Например, при `a = 10` и `b = 5` выражение `a >= 10 OR b > 10` даёт `TRUE`.

Приоритет операций, от высшего к низшему (упрощённо, полная таблица — в [Operator Precedence](https://www.postgresql.org/docs/current/sql-syntax-lexical.html#SQL-PRECEDENCE)):

1. `^`
2. `*`, `/`, `%`
3. `+`, `-`
4. `BETWEEN`, `IN`, `LIKE`
5. сравнения `=`, `<>`, `<`, `>`, `<=`, `>=`
6. `IS NULL`, `IS NOT NULL`
7. `NOT`
8. `AND`
9. `OR`

Скобки повышают приоритет, как в математике. `AND` сильнее `OR`, поэтому `a OR b AND c` — это `a OR (b AND c)`;
при сомнениях ставлю скобки.

## Итоги

- `SELECT ... FROM` — базовый запрос, `ORDER BY` сортирует, `LIMIT` ограничивает число строк.
- `CAST` и `::` меняют тип в результате, `DATE_PART` достаёт часть даты.
- `NULL` — отсутствие значения, `COALESCE` подставляет замену, но все аргументы должны быть одного типа.
- `CONCAT` склеивает строки и пропускает `NULL`, `||` — нет.
- Деление целых в PostgreSQL целочисленное, `ROUND` не меняет тип.
- `CASE` проверяет условия сверху вниз; логика в SQL трёхзначная.

## Источники

- [Симулятор SQL (karpov.courses)](https://karpov.courses/simulator-sql)
- [PostgreSQL: Date/Time Functions](https://www.postgresql.org/docs/current/functions-datetime.html)
- [PostgreSQL: Conditional Expressions (CASE, COALESCE)](https://www.postgresql.org/docs/current/functions-conditional.html)
- [PostgreSQL: Logical Operators](https://www.postgresql.org/docs/current/functions-logical.html)
- [PostgreSQL Tutorial: DATE_PART](https://www.postgresqltutorial.com/postgresql-date-functions/postgresql-date_part/)
