"""Оконные функции: ранжирование, LAG/LEAD, нарастающий итог, рамки окна."""

from datetime import timedelta
from decimal import Decimal

import pytest

from conftest import rows

# Стоимость заказа: разворачиваем массив товаров в строки и суммируем цены.
ORDER_TOTALS_CTE = """
WITH items AS (
    SELECT order_id, unnest(product_ids) AS product_id
    FROM orders
),
order_totals AS (
    SELECT o.order_id, o.user_id, o.creation_time, SUM(p.price) AS total
    FROM orders AS o
    JOIN items AS i ON i.order_id = o.order_id
    JOIN products AS p ON p.product_id = i.product_id
    GROUP BY o.order_id, o.user_id, o.creation_time
)
"""

RANKING_SQL = """
SELECT product_id,
       ROW_NUMBER() OVER (ORDER BY price DESC, product_id) AS rn,
       RANK()       OVER (ORDER BY price DESC)             AS rnk,
       DENSE_RANK() OVER (ORDER BY price DESC)             AS dense_rnk
FROM products
ORDER BY rn
"""

# Самый дорогой товар в каждой категории: ROW_NUMBER в подзапросе, фильтр снаружи.
TOP1_PER_CATEGORY_SQL = """
SELECT category_id, product_id, name
FROM (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY category_id ORDER BY price DESC) AS rn
    FROM products
) AS ranked
WHERE rn = 1
ORDER BY category_id
"""

LAG_LEAD_SQL = """
SELECT order_id,
       LAG(order_id)  OVER w AS prev_order,
       LEAD(order_id) OVER w AS next_order,
       creation_time - LAG(creation_time) OVER w AS since_prev
FROM orders
WHERE user_id = 1
WINDOW w AS (PARTITION BY user_id ORDER BY creation_time)
ORDER BY creation_time
"""

RUNNING_TOTAL_SQL = ORDER_TOTALS_CTE + """
SELECT order_id, total,
       SUM(total) OVER (ORDER BY creation_time) AS running_total
FROM order_totals
ORDER BY creation_time
"""

# Рамка по умолчанию при ORDER BY — RANGE: строки с одинаковым значением (peers) входят вместе.
RANGE_VS_ROWS_SQL = """
SELECT product_id, price,
       SUM(price) OVER (ORDER BY price) AS range_sum,
       SUM(price) OVER (ORDER BY price, product_id
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS rows_sum
FROM products
ORDER BY price, product_id
"""

LAST_VALUE_SQL = """
SELECT product_id,
       LAST_VALUE(name) OVER (ORDER BY price, product_id) AS last_default,
       LAST_VALUE(name) OVER (ORDER BY price, product_id
                              ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_full
FROM products
ORDER BY price, product_id
"""

MOVING_AVG_SQL = ORDER_TOTALS_CTE + """
SELECT order_id,
       AVG(total) OVER (ORDER BY creation_time
                        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS avg_3
FROM order_totals
ORDER BY creation_time
"""

# В отличие от GROUP BY окно не схлопывает строки: у каждой строки остаётся своя цена.
SHARE_OF_CATEGORY_SQL = """
SELECT product_id,
       ROUND(100 * price / SUM(price) OVER (PARTITION BY category_id), 1) AS pct
FROM products
WHERE category_id = 3
ORDER BY product_id
"""


def test_row_number_rank_dense_rank(con):
    # Цены: 800, 300, 120, 120, 80, 45 — у товаров 2 и 5 ничья.
    assert rows(con, RANKING_SQL) == [
        (6, 1, 1, 1),
        (3, 2, 2, 2),
        (2, 3, 3, 3),
        (5, 4, 3, 3),
        (1, 5, 5, 4),
        (4, 6, 6, 5),
    ]


def test_top1_per_group(con):
    assert rows(con, TOP1_PER_CATEGORY_SQL) == [
        (3, 2, "чай зеленый"),
        (4, 3, "кофе"),
        (5, 5, "чипсы"),
        (6, 6, "икра"),
    ]


def test_lag_lead(con):
    assert rows(con, LAG_LEAD_SQL) == [
        (101, None, 102, None),
        (102, 101, 104, timedelta(days=2, hours=2)),
        (104, 102, None, timedelta(days=5, hours=6)),
    ]


def test_running_total(con):
    result = rows(con, RUNNING_TOTAL_SQL)
    assert [r[2] for r in result] == [125, 425, 710, 1510, 1590, 1635, 1755, 2355]


def test_default_frame_is_range(con):
    assert rows(con, RANGE_VS_ROWS_SQL) == [
        (4, Decimal("45"), Decimal("45"), Decimal("45")),
        (1, Decimal("80"), Decimal("125"), Decimal("125")),
        (2, Decimal("120"), Decimal("365"), Decimal("245")),  # RANGE захватил и чипсы
        (5, Decimal("120"), Decimal("365"), Decimal("365")),
        (3, Decimal("300"), Decimal("665"), Decimal("665")),
        (6, Decimal("800"), Decimal("1465"), Decimal("1465")),
    ]


def test_last_value_needs_full_frame(con):
    result = rows(con, LAST_VALUE_SQL)
    # Рамка по умолчанию заканчивается на текущей строке, поэтому LAST_VALUE = текущее имя.
    assert [r[1] for r in result] == ["сухарики", "чай черный", "чай зеленый", "чипсы", "кофе", "икра"]
    assert {r[2] for r in result} == {"икра"}


def test_moving_average(con):
    result = [float(r[1]) for r in rows(con, MOVING_AVG_SQL)]
    expected = [125, 212.5, 710 / 3, 1385 / 3, 1165 / 3, 925 / 3, 245 / 3, 255]
    assert result == pytest.approx(expected)


def test_window_keeps_rows(con):
    # Чай: 80 и 120 из 200.
    assert rows(con, SHARE_OF_CATEGORY_SQL) == [(1, Decimal("40.0")), (2, Decimal("60.0"))]
