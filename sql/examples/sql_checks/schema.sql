-- Маленькая схема в духе «Симулятора SQL»: пользователи, товары, заказы, действия.
-- Скрипт выполняется и в DuckDB, и в PostgreSQL 17.

CREATE TABLE users (
    user_id    INTEGER PRIMARY KEY,
    birth_date DATE,              -- бывает NULL, как в курсе
    sex        VARCHAR NOT NULL
);

CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    parent_id   INTEGER,          -- NULL у корня дерева
    name        VARCHAR NOT NULL
);

CREATE TABLE products (
    product_id  INTEGER PRIMARY KEY,
    name        VARCHAR NOT NULL,
    price       NUMERIC(10, 2) NOT NULL,
    category_id INTEGER NOT NULL
);

CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    user_id       INTEGER,        -- NULL у гостевого заказа: ловушка для NOT IN
    creation_time TIMESTAMP NOT NULL,
    product_ids   INTEGER[] NOT NULL
);

CREATE TABLE user_actions (
    user_id  INTEGER NOT NULL,
    order_id INTEGER NOT NULL,
    action   VARCHAR NOT NULL,    -- 'create_order' | 'cancel_order'
    time     TIMESTAMP NOT NULL
);

INSERT INTO users VALUES
    (1, '1990-05-01', 'male'),
    (2, '1995-03-10', 'female'),
    (3, NULL,         'female'),
    (4, '1988-11-20', 'male'),
    (5, '2000-01-15', 'female');  -- ни одного заказа

INSERT INTO categories VALUES
    (1, NULL, 'Продукты'),
    (2, 1,    'Напитки'),
    (3, 2,    'Чай'),
    (4, 2,    'Кофе'),
    (5, 1,    'Снеки'),
    (6, 1,    'Деликатесы');

INSERT INTO products VALUES
    (1, 'чай черный',  80.00,  3),
    (2, 'чай зеленый', 120.00, 3),
    (3, 'кофе',        300.00, 4),
    (4, 'сухарики',    45.00,  5),
    (5, 'чипсы',       120.00, 5),  -- та же цена, что у зелёного чая: проверяем RANK
    (6, 'икра',        800.00, 6);

INSERT INTO orders VALUES
    (101, 1,    '2022-08-25 10:00:00', ARRAY[1, 4]),
    (102, 1,    '2022-08-27 12:00:00', ARRAY[3]),
    (103, 2,    '2022-08-28 09:00:00', ARRAY[2, 5, 4]),
    (104, 1,    '2022-09-01 18:00:00', ARRAY[6]),
    (105, 4,    '2022-09-02 11:00:00', ARRAY[1]),
    (106, NULL, '2022-09-03 15:00:00', ARRAY[4]),     -- гостевой заказ
    (107, 2,    '2022-09-05 00:00:00', ARRAY[5]),     -- ровно полночь: ловушка BETWEEN
    (108, 3,    '2022-09-06 13:00:00', ARRAY[3, 3]);

INSERT INTO user_actions VALUES
    (1, 101, 'create_order', '2022-08-25 10:00:00'),
    (1, 102, 'create_order', '2022-08-27 12:00:00'),
    (1, 102, 'cancel_order', '2022-08-27 12:30:00'),
    (2, 103, 'create_order', '2022-08-28 09:00:00'),
    (1, 104, 'create_order', '2022-09-01 18:00:00'),
    (4, 105, 'create_order', '2022-09-02 11:00:00'),
    (4, 105, 'cancel_order', '2022-09-02 11:10:00'),
    (2, 107, 'create_order', '2022-09-05 00:00:00'),
    (3, 108, 'create_order', '2022-09-06 13:00:00');
