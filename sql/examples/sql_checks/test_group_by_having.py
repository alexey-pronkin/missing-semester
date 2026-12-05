"""GROUP BY, HAVING, FILTER: задачи из уроков 3-4 «Симулятора SQL» на маленьких данных."""

from conftest import rows

USERS_BY_SEX_SQL = """
SELECT sex, COUNT(user_id) AS users_count
FROM users
GROUP BY sex
ORDER BY users_count
"""

# Группировка по выражению; в PostgreSQL можно сослаться на алиас из SELECT.
ORDERS_BY_SIZE_SQL = """
SELECT array_length(product_ids, 1) AS order_size, COUNT(order_id) AS orders_count
FROM orders
GROUP BY order_size
HAVING COUNT(order_id) > 1
ORDER BY order_size
"""

# Решение из урока 3: пользователи, которые ни разу не отменяли заказ.
NEVER_CANCELLED_SQL = """
SELECT COUNT(DISTINCT user_id)
     - COUNT(DISTINCT user_id) FILTER (WHERE action = 'cancel_order') AS users_count
FROM user_actions
"""

# Решение из урока 4: доля отменённых заказов по пользователям.
CANCEL_RATE_SQL = """
SELECT user_id,
       ROUND(COUNT(action) FILTER (WHERE action = 'cancel_order')
             / COUNT(DISTINCT order_id)::DECIMAL, 2) AS cancel_rate
FROM user_actions
GROUP BY user_id
ORDER BY user_id
"""

# COUNT(*) считает строки, COUNT(column) — только не-NULL значения.
COUNT_STAR_VS_COLUMN_SQL = """
SELECT COUNT(*), COUNT(birth_date) FROM users
"""

# WHERE фильтрует строки до группировки, HAVING — группы после неё.
WHERE_VS_HAVING_SQL = """
SELECT user_id, COUNT(*) AS created
FROM user_actions
WHERE action = 'create_order'
GROUP BY user_id
HAVING COUNT(*) >= 2
ORDER BY user_id
"""

# Ловушка: алиас совпадает с именем исходной колонки. GROUP BY берёт колонку time,
# а не алиас, поэтому два действия за 2022-08-27 остаются отдельными группами.
ALIAS_SHADOWING_SQL = """
SELECT CAST(time AS DATE) AS time, COUNT(*)
FROM user_actions
WHERE user_id = 1
GROUP BY time
ORDER BY 1
"""

ALIAS_FIXED_SQL = """
SELECT CAST(time AS DATE) AS day, COUNT(*)
FROM user_actions
WHERE user_id = 1
GROUP BY day
ORDER BY 1
"""

# Последний заказ создан до 2022-09-02: фильтр по агрегату MAX — только в HAVING.
LAST_ORDER_BEFORE_SQL = """
SELECT user_id
FROM user_actions
WHERE action = 'create_order'
GROUP BY user_id
HAVING MAX(time) < DATE '2022-09-02'
ORDER BY user_id
"""


def test_group_by_sex(con):
    assert rows(con, USERS_BY_SEX_SQL) == [("male", 2), ("female", 3)]


def test_group_by_alias_and_having(con):
    # Размеры заказов: 2, 1, 3, 1, 1, 1, 1, 2 -> размер 1 встречается 5 раз, размер 2 — 2 раза.
    assert rows(con, ORDERS_BY_SIZE_SQL) == [(1, 5), (2, 2)]


def test_filter_clause(con):
    # В действиях есть пользователи 1, 2, 3, 4; отменяли 1 и 4.
    assert rows(con, NEVER_CANCELLED_SQL) == [(2,)]


def test_cancel_rate(con):
    # В PostgreSQL здесь numeric, в DuckDB — DOUBLE (см. test_duckdb_vs_postgres.py).
    result = [(user_id, float(rate)) for user_id, rate in rows(con, CANCEL_RATE_SQL)]
    assert result == [(1, 0.33), (2, 0.0), (3, 0.0), (4, 1.0)]


def test_count_star_vs_count_column(con):
    assert rows(con, COUNT_STAR_VS_COLUMN_SQL) == [(5, 4)]


def test_where_then_having(con):
    assert rows(con, WHERE_VS_HAVING_SQL) == [(1, 3), (2, 2)]


def test_having_on_max(con):
    # У пользователя 1 последний заказ 2022-09-01, у 4 — 2022-09-02 11:00, у 2 и 3 — позже.
    assert rows(con, LAST_ORDER_BEFORE_SQL) == [(1,)]


def test_alias_shadowed_by_column(con):
    assert len(rows(con, ALIAS_SHADOWING_SQL)) == 4
    assert len(rows(con, ALIAS_FIXED_SQL)) == 3
