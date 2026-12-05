"""NULL в фильтрах и JOIN: NOT IN против NOT EXISTS, LEFT JOIN, BETWEEN по времени."""

from conftest import rows

# В orders есть гостевой заказ с user_id = NULL.
NOT_IN_SQL = """
SELECT user_id FROM users
WHERE user_id NOT IN (SELECT user_id FROM orders)
"""

NOT_IN_FILTERED_SQL = """
SELECT user_id FROM users
WHERE user_id NOT IN (SELECT user_id FROM orders WHERE user_id IS NOT NULL)
"""

NOT_EXISTS_SQL = """
SELECT u.user_id FROM users AS u
WHERE NOT EXISTS (SELECT 1 FROM orders AS o WHERE o.user_id = u.user_id)
"""

ANTI_JOIN_SQL = """
SELECT u.user_id
FROM users AS u
LEFT JOIN orders AS o ON o.user_id = u.user_id
WHERE o.order_id IS NULL
"""

IN_SQL = """
SELECT user_id FROM users
WHERE user_id IN (SELECT user_id FROM orders)
ORDER BY user_id
"""

THREE_VALUED_SQL = """
SELECT 3 NOT IN (1, 2, NULL), 1 IN (1, NULL), NULL = NULL, NULL IS NULL,
       NULL IS DISTINCT FROM NULL, 1 IS DISTINCT FROM NULL
"""

# Условие на правую таблицу в ON сохраняет всех пользователей, а в WHERE превращает LEFT JOIN во INNER.
LEFT_JOIN_ON_SQL = """
SELECT u.user_id, COUNT(o.order_id) AS orders_count
FROM users AS u
LEFT JOIN orders AS o
       ON o.user_id = u.user_id AND o.creation_time >= TIMESTAMP '2022-09-02 00:00:00'
GROUP BY u.user_id
ORDER BY u.user_id
"""

LEFT_JOIN_WHERE_SQL = """
SELECT u.user_id, COUNT(o.order_id) AS orders_count
FROM users AS u
LEFT JOIN orders AS o ON o.user_id = u.user_id
WHERE o.creation_time >= TIMESTAMP '2022-09-02 00:00:00'
GROUP BY u.user_id
ORDER BY u.user_id
"""

# COUNT(*) после LEFT JOIN считает и строку-заглушку с NULL.
COUNT_AFTER_LEFT_JOIN_SQL = """
SELECT u.user_id, COUNT(*) AS count_star, COUNT(o.order_id) AS count_orders
FROM users AS u
LEFT JOIN orders AS o ON o.user_id = u.user_id
WHERE u.user_id = 5
GROUP BY u.user_id
"""

# Гостевой заказ не находит пару ни в INNER, ни в LEFT JOIN от users: NULL ничему не равен.
FULL_JOIN_SQL = """
SELECT o.order_id
FROM users AS u
FULL JOIN orders AS o ON o.user_id = u.user_id
WHERE u.user_id IS NULL
"""

# Как в задаче урока 2: BETWEEN с датой на правой границе захватывает ровно полночь.
BETWEEN_SQL = """
SELECT order_id FROM orders
WHERE creation_time BETWEEN '2022-08-25' AND '2022-09-05'
ORDER BY order_id
"""

HALF_OPEN_SQL = """
SELECT order_id FROM orders
WHERE creation_time >= '2022-08-25' AND creation_time < '2022-09-05'
ORDER BY order_id
"""


def test_not_in_with_null_returns_nothing(con):
    assert rows(con, NOT_IN_SQL) == []


def test_not_in_without_null(con):
    assert rows(con, NOT_IN_FILTERED_SQL) == [(5,)]


def test_not_exists(con):
    assert rows(con, NOT_EXISTS_SQL) == [(5,)]


def test_left_join_anti_join(con):
    assert rows(con, ANTI_JOIN_SQL) == [(5,)]


def test_in_is_not_affected(con):
    assert [r[0] for r in rows(con, IN_SQL)] == [1, 2, 3, 4]


def test_three_valued_logic(con):
    assert rows(con, THREE_VALUED_SQL) == [(None, True, None, True, False, True)]


def test_left_join_condition_in_on(con):
    assert rows(con, LEFT_JOIN_ON_SQL) == [(1, 0), (2, 1), (3, 1), (4, 1), (5, 0)]


def test_left_join_condition_in_where(con):
    assert rows(con, LEFT_JOIN_WHERE_SQL) == [(2, 1), (3, 1), (4, 1)]


def test_count_star_after_left_join(con):
    assert rows(con, COUNT_AFTER_LEFT_JOIN_SQL) == [(5, 1, 0)]


def test_full_join_shows_unmatched_order(con):
    assert rows(con, FULL_JOIN_SQL) == [(106,)]


def test_between_includes_midnight(con):
    assert 107 in [r[0] for r in rows(con, BETWEEN_SQL)]


def test_half_open_interval(con):
    assert [r[0] for r in rows(con, HALF_OPEN_SQL)] == [101, 102, 103, 104, 105, 106]
