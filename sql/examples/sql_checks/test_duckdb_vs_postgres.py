"""Где DuckDB ведёт себя не как PostgreSQL.

Каждый тест фиксирует поведение DuckDB, а в комментарии записано, что вернёт PostgreSQL
(проверял на PostgreSQL 17.12). Если DuckDB поменяет поведение, тест упадёт.
"""

from conftest import rows


def test_integer_division(con):
    # PostgreSQL: 5 / 2 = 2 (целочисленное деление), поэтому в курсе приводят к DECIMAL.
    # DuckDB: / всегда даёт дробное число, целочисленное деление — оператор //.
    assert rows(con, "SELECT 5 / 2, 5 // 2") == [(2.5, 2)]


def test_having_alias(con):
    # PostgreSQL: ERROR: column "s" does not exist — алиасы из SELECT в HAVING не видны.
    sql = """
    SELECT user_id, COUNT(*) AS s FROM user_actions GROUP BY user_id HAVING s > 2
    """
    assert rows(con, sql) == [(1, 4)]


def test_coalesce_mixed_types(con):
    # PostgreSQL: ERROR: invalid input syntax for type integer: "I am not NULL" —
    # все аргументы COALESCE приводятся к одному типу.
    assert rows(con, "SELECT COALESCE(NULL, 25, 'I am not NULL')") == [(25,)]


def test_array_length_of_empty_array(con):
    # PostgreSQL: array_length('{}'::int[], 1) IS NULL, а cardinality('{}'::int[]) = 0.
    assert rows(con, "SELECT array_length([]::INTEGER[], 1)") == [(0,)]


def test_qualify(con):
    # PostgreSQL: QUALIFY нет, оконную функцию фильтруют во внешнем запросе.
    sql = """
    SELECT product_id FROM products
    QUALIFY ROW_NUMBER() OVER (PARTITION BY category_id ORDER BY price DESC) = 1
    ORDER BY product_id
    """
    assert [r[0] for r in rows(con, sql)] == [2, 3, 5, 6]


def test_select_alias_in_where(con):
    # PostgreSQL: ERROR: column "double_price" does not exist — WHERE выполняется до SELECT.
    # DuckDB разрешает ссылаться на алиас из SELECT в WHERE.
    sql = "SELECT product_id, price * 2 AS double_price FROM products WHERE double_price > 500"
    assert [r[0] for r in rows(con, sql)] == [3, 6]


def test_division_by_decimal_returns_double(con):
    # PostgreSQL: COUNT(...) / x::DECIMAL возвращает numeric, ROUND(numeric, 2) — numeric.
    # DuckDB: / даёт DOUBLE, поэтому сравниваю как float.
    assert rows(con, "SELECT typeof(ROUND(1 / 3::DECIMAL, 2))") == [("DOUBLE",)]
