# Урок 5. Подзапросы (subqueries) и CTE

Конспект пятого урока «Симулятора SQL»: порядок выполнения запроса, подзапросы в `FROM`, `WHERE` и `SELECT`,
табличные выражения `WITH`. Решения задач урока лежат в [p5.sql](p5.sql).

## Порядок выполнения запроса

Пишутся части запроса в одном порядке, а выполняются в другом. Упрощённо PostgreSQL выполняет их так:

```sql
FROM / JOIN  -- источники данных
WHERE        -- фильтрация строк
GROUP BY     -- группировка и агрегация
HAVING       -- фильтрация групп
             -- оконные функции
SELECT       -- вычисление выражений и алиасов
DISTINCT     -- удаление дубликатов
ORDER BY     -- сортировка
LIMIT        -- ограничение числа строк
```

Отсюда несколько следствий:

- В `WHERE` нельзя использовать алиасы и вычисления из `SELECT` и нельзя использовать агрегаты: на этом шаге их ещё нет.
- В `HAVING` агрегаты можно, а алиасы из `SELECT` в PostgreSQL нельзя, поэтому агрегат приходится повторить.
- В `ORDER BY` алиасы из `SELECT` использовать можно: сортировка идёт после `SELECT`.
- Оконные функции нельзя писать в `WHERE`; чтобы отфильтровать по ним, нужен подзапрос (см. [оконные функции](../postgresql/window-functions.md)).

Это логический порядок. Планировщик может выполнять запрос иначе (например, протолкнуть условие внутрь подзапроса),
но результат будет таким, как будто шаги шли по порядку.

### WHERE или HAVING

Условие на неагрегированную колонку можно написать и в `WHERE`, и в `HAVING`, результат одинаковый:

```sql
SELECT sex, COUNT(user_id)
FROM users
WHERE sex != 'male'
GROUP BY sex;

SELECT sex, COUNT(user_id)
FROM users
GROUP BY sex
HAVING sex != 'male';
```

Но такие условия лучше писать в `WHERE`: лишние строки отбрасываются до группировки, и база не тратит ресурсы на группы,
которые потом всё равно отфильтрует.

## Где можно использовать подзапрос

Подзапрос — обычный запрос внутри другого запроса. Его можно поставить:

| Где | Что должен вернуть подзапрос |
|---|---|
| `FROM` | любую таблицу; ей нужно дать алиас |
| `SELECT` | одно значение (скалярный подзапрос) |
| `WHERE` / `HAVING` с `=`, `>`, `<` | одно значение |
| `WHERE` / `HAVING` с `IN` | один столбец, сколько угодно строк |
| `WHERE` с `EXISTS` | что угодно, важен только факт наличия строк |

Скалярный подзапрос, который не вернул ни одной строки, даёт `NULL`, а если вернул больше одной строки — ошибку
`more than one row returned by a subquery used as an expression`.

### Подзапрос в FROM

К результату подзапроса обращаюсь как к таблице:

```sql
SELECT column_1
FROM (
    SELECT column_1, column_2
    FROM table_name
) AS subquery_1;
```

Таблице из подзапроса нужно дать алиас (здесь `subquery_1`). До PostgreSQL 16 без алиаса запрос падал с ошибкой,
с 16-й версии алиас стал необязательным, но я пишу его всегда: так запрос читается проще и работает в любой версии.

Уровней вложенности может быть несколько. К исходной таблице обращается только самый внутренний подзапрос, получается матрёшка:

```sql
SELECT column_1
FROM (
    SELECT column_1, column_2
    FROM (
        SELECT column_1, column_2, column_3
        FROM table_name
    ) AS subquery_1
) AS subquery_2;
```

Пример из задач: среднее число заказов на пользователя. Сначала считаю заказы каждого пользователя, потом усредняю:

```sql
SELECT ROUND(AVG(orders_count), 2) AS orders_avg
FROM (
    SELECT user_id, COUNT(DISTINCT order_id) AS orders_count
    FROM user_actions
    GROUP BY user_id
) AS c_orders;
```

### Подзапрос в WHERE: одно значение

Агрегат нельзя писать прямо в `WHERE`, поэтому такой запрос не работает:

```sql
SELECT column_name
FROM table_name
WHERE column_name = MAX(column_name);  -- ошибка: aggregate functions are not allowed in WHERE
```

А с подзапросом работает: подзапрос вернёт одно значение, и с ним можно сравнивать или делать арифметику:

```sql
SELECT product_id, name, price
FROM products
WHERE price = (SELECT MIN(price) FROM products);

SELECT product_id, name, price
FROM products
WHERE price >= (SELECT AVG(price) FROM products) + 20;
```

Типичная задача — посчитать что-то за последнюю неделю данных. Последнюю дату беру подзапросом, а неделю отнимаю как `INTERVAL`:

```sql
SELECT COUNT(DISTINCT user_id) AS users_count
FROM user_actions
WHERE time > (SELECT MAX(time) FROM user_actions) - INTERVAL '1 week';
```

`NOW()` возвращает текущие дату и время (момент начала транзакции), с ним работает та же арифметика:

```sql
SELECT NOW() - INTERVAL '1 year 2 months 1 week';
```

### Подзапрос в WHERE: список значений

С `IN` подзапрос может вернуть много строк, но только один столбец:

```sql
SELECT courier_id
FROM courier_actions
WHERE action = 'deliver_order'
  AND order_id IN (
      SELECT order_id
      FROM user_actions
      WHERE user_id = 500
  );
```

Заказы, которые не отменили:

```sql
SELECT order_id
FROM user_actions
WHERE order_id NOT IN (
    SELECT order_id
    FROM user_actions
    WHERE action = 'cancel_order'
)
ORDER BY order_id
LIMIT 1000;
```

> **Ловушка.** Если подзапрос под `NOT IN` вернёт хотя бы один `NULL`, внешний запрос не вернёт ни одной строки.
> Здесь `order_id` не бывает `NULL`, поэтому запрос корректен, но в общем случае безопаснее `NOT EXISTS`.
> Разбор с тестом — в заметке [JOIN и NULL](../postgresql/joins-and-null.md#not-in-и-null).

### Подзапрос в SELECT

Скалярный подзапрос в `SELECT` выводит одно значение напротив каждой строки, и его можно использовать в вычислениях:

```sql
SELECT price,
       (SELECT MAX(price) FROM products) AS max_price,
       (SELECT MAX(price) FROM products) - price AS diff
FROM products;
```

Алиас для такого подзапроса необязателен, но без него колонка будет называться невнятно.

## CTE: оператор WITH

Если один и тот же подзапрос нужен в нескольких местах или вложенность становится слишком глубокой, выношу его в
табличное выражение (CTE, common table expression). Оно живёт только в рамках одного запроса:

```sql
WITH subquery_1 AS (
    SELECT column_1, column_2
    FROM table_name
)
SELECT column_1
FROM subquery_1;
```

В одном `WITH` можно объявить несколько выражений через запятую, и каждое следующее может ссылаться на предыдущие.
Матрёшка из примера выше становится последовательностью шагов:

```sql
WITH subquery_1 AS (
    SELECT column_1, column_2, column_3
    FROM table_name
),
subquery_2 AS (
    SELECT column_1, column_2
    FROM subquery_1
)
SELECT column_1
FROM subquery_2;
```

В `WHERE` к CTE нельзя обратиться просто по имени, нужен подзапрос `SELECT ... FROM cte`. Для `IN` в нём должен быть
один столбец, для сравнения через `=` — одно значение:

```sql
WITH cancelled AS (
    SELECT order_id FROM user_actions WHERE action = 'cancel_order'
)
SELECT DISTINCT order_id
FROM user_actions
WHERE order_id NOT IN (SELECT order_id FROM cancelled);
```

Последняя задача урока: для каждого пользователя число заказов, среднее по всем пользователям и отклонение от среднего.
CTE позволяет не писать подзапрос с подсчётом дважды:

```sql
WITH orders_count_table AS (
    SELECT user_id, COUNT(DISTINCT order_id) AS orders_count
    FROM user_actions
    GROUP BY user_id
)
SELECT user_id,
       orders_count,
       (SELECT ROUND(AVG(orders_count), 2) FROM orders_count_table) AS orders_avg,
       orders_count - (SELECT ROUND(AVG(orders_count), 2) FROM orders_count_table) AS orders_diff
FROM orders_count_table
ORDER BY user_id
LIMIT 1000;
```

Тот же запрос проверен на маленьких данных тестом `test_cte_avg_and_diff` в [sql_checks](../examples/sql_checks/test_cte.py).
Короче через оконную функцию: `ROUND(AVG(orders_count) OVER (), 2)`.

### Как PostgreSQL выполняет CTE

- До PostgreSQL 12 каждое CTE выполнялось отдельно и материализовалось — служило «барьером оптимизации»:
  условия снаружи не проталкивались внутрь.
- С PostgreSQL 12 CTE без побочных эффектов, на которое ссылаются один раз, встраивается в запрос как обычный подзапрос.
  Поведением можно управлять явно: `WITH x AS MATERIALIZED (...)` или `AS NOT MATERIALIZED (...)`.

### Рекурсивные CTE

`WITH RECURSIVE` позволяет обходить деревья и графы: категории с подкатегориями, сотрудников и руководителей.
Запрос состоит из якоря и рекурсивной части, соединённых `UNION ALL`:

```sql
WITH RECURSIVE tree AS (
    SELECT category_id, CAST(name AS TEXT) AS path, 0 AS depth
    FROM categories
    WHERE parent_id IS NULL                    -- якорь: корни дерева
    UNION ALL
    SELECT c.category_id, t.path || ' > ' || c.name, t.depth + 1
    FROM categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id  -- шаг: дети уже найденных
)
SELECT * FROM tree;
```

Рекурсия останавливается, когда шаг не находит новых строк. Ещё примеры (поддерево, календарь без пропусков) — в
[test_cte.py](../examples/sql_checks/test_cte.py).

## Итоги

- Логический порядок: `FROM` → `WHERE` → `GROUP BY` → `HAVING` → окна → `SELECT` → `DISTINCT` → `ORDER BY` → `LIMIT`.
- Подзапрос в `FROM` — таблица с алиасом, в `SELECT` и при сравнении — одно значение, в `IN` — один столбец.
- `NOT IN` с `NULL` в подзапросе возвращает пустой результат; безопаснее `NOT EXISTS`.
- `WITH` разбивает сложный запрос на шаги; с PostgreSQL 12 CTE по умолчанию встраиваются в запрос.

## Источники

- [Симулятор SQL (karpov.courses)](https://karpov.courses/simulator-sql)
- [PostgreSQL: Subquery Expressions](https://www.postgresql.org/docs/current/functions-subquery.html)
- [PostgreSQL: WITH Queries (CTE)](https://www.postgresql.org/docs/current/queries-with.html)
- [PostgreSQL: Date/Time Operators (INTERVAL)](https://www.postgresql.org/docs/current/functions-datetime.html)
- [PostgreSQL 16 Release Notes: необязательный алиас у подзапроса в FROM](https://www.postgresql.org/docs/16/release-16.html)
