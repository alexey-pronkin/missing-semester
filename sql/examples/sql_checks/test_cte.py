"""CTE (WITH) и рекурсивные CTE."""

from datetime import date
from decimal import Decimal

from conftest import rows

# Последняя задача урока 5: число заказов пользователя, среднее по всем и отклонение от среднего.
ORDERS_DIFF_SQL = """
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
"""

# Заказы без отмены: CTE как список значений для IN / NOT IN.
NOT_CANCELLED_SQL = """
WITH cancelled AS (
    SELECT order_id FROM user_actions WHERE action = 'cancel_order'
)
SELECT DISTINCT order_id
FROM user_actions
WHERE order_id NOT IN (SELECT order_id FROM cancelled)
ORDER BY order_id
"""

# Дерево категорий. CAST в якорной части — страховка для PostgreSQL: если колонка
# объявлена как varchar(80), то без него запрос падает с ошибкой «column 2 has type
# character varying(80) in non-recursive term but type character varying overall».
CATEGORY_TREE_SQL = """
WITH RECURSIVE tree AS (
    SELECT category_id, CAST(name AS TEXT) AS path, 0 AS depth
    FROM categories
    WHERE parent_id IS NULL
    UNION ALL
    SELECT c.category_id, t.path || ' > ' || c.name, t.depth + 1
    FROM categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
)
SELECT category_id, path, depth
FROM tree
ORDER BY category_id
"""

# Все товары в категории «Напитки» и её подкатегориях.
SUBTREE_PRODUCTS_SQL = """
WITH RECURSIVE sub AS (
    SELECT category_id FROM categories WHERE name = 'Напитки'
    UNION ALL
    SELECT c.category_id
    FROM categories AS c
    JOIN sub ON c.parent_id = sub.category_id
)
SELECT product_id
FROM products
WHERE category_id IN (SELECT category_id FROM sub)
ORDER BY product_id
"""

# Генерация дней рекурсией и LEFT JOIN, чтобы дни без заказов тоже попали в отчёт с нулём.
DAILY_ORDERS_SQL = """
WITH RECURSIVE days AS (
    SELECT DATE '2022-09-01' AS day
    UNION ALL
    SELECT day + 1 FROM days WHERE day < DATE '2022-09-06'
)
SELECT d.day, COUNT(o.order_id) AS orders_count
FROM days AS d
LEFT JOIN orders AS o ON CAST(o.creation_time AS DATE) = d.day
GROUP BY d.day
ORDER BY d.day
"""


def test_cte_avg_and_diff(con):
    # Заказов: 3, 2, 1, 1 -> среднее 1.75.
    assert rows(con, ORDERS_DIFF_SQL) == [
        (1, 3, Decimal("1.75"), Decimal("1.25")),
        (2, 2, Decimal("1.75"), Decimal("0.25")),
        (3, 1, Decimal("1.75"), Decimal("-0.75")),
        (4, 1, Decimal("1.75"), Decimal("-0.75")),
    ]


def test_cte_in_where(con):
    assert [r[0] for r in rows(con, NOT_CANCELLED_SQL)] == [101, 103, 104, 107, 108]


def test_recursive_tree(con):
    assert rows(con, CATEGORY_TREE_SQL) == [
        (1, "Продукты", 0),
        (2, "Продукты > Напитки", 1),
        (3, "Продукты > Напитки > Чай", 2),
        (4, "Продукты > Напитки > Кофе", 2),
        (5, "Продукты > Снеки", 1),
        (6, "Продукты > Деликатесы", 1),
    ]


def test_recursive_subtree(con):
    assert [r[0] for r in rows(con, SUBTREE_PRODUCTS_SQL)] == [1, 2, 3]


def test_recursive_calendar_fills_gaps(con):
    assert rows(con, DAILY_ORDERS_SQL) == [
        (date(2022, 9, 1), 1),
        (date(2022, 9, 2), 1),
        (date(2022, 9, 3), 1),
        (date(2022, 9, 4), 0),
        (date(2022, 9, 5), 1),
        (date(2022, 9, 6), 1),
    ]
