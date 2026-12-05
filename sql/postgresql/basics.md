# Основы PostgreSQL: таблицы, INSERT, SELECT, UPDATE, DELETE

Минимальный цикл работы с таблицей по официальному туториалу PostgreSQL: создать, наполнить, прочитать, изменить, удалить.
Все запросы проверял на PostgreSQL 17. Шпаргалка по всему остальному — [postgresql-15-A4.pdf](postgresql-15-A4.pdf).

## Создание таблиц

```sql
CREATE TABLE weather (
    city    varchar(80),
    temp_lo int,   -- минимальная температура
    temp_hi int,   -- максимальная температура
    prcp    real,  -- осадки
    date    date
);

CREATE TABLE cities (
    name     varchar(80),
    location point  -- геометрический тип PostgreSQL: пара координат
);
```

`--` начинает комментарий до конца строки. Имена и ключевые слова нечувствительны к регистру, если не взяты в двойные кавычки.

## INSERT

Значения перечисляются в порядке колонок таблицы:

```sql
INSERT INTO weather VALUES ('San Francisco', 46, 50, 0.25, '1994-11-27');
INSERT INTO cities VALUES ('San Francisco', '(-194.0, 53.0)');
```

Надёжнее явно указывать колонки: запрос не сломается, если порядок колонок поменяется, а пропущенные колонки получат `NULL`
(или значение по умолчанию):

```sql
INSERT INTO weather (city, temp_lo, temp_hi, prcp, date)
VALUES ('San Francisco', 43, 57, 0.0, '1994-11-29');

INSERT INTO weather (date, city, temp_hi, temp_lo)
VALUES ('1994-11-29', 'Hayward', 54, 37);  -- prcp будет NULL
```

## SELECT и JOIN

```sql
SELECT city, (temp_hi + temp_lo) / 2 AS temp_avg, date
FROM weather;
```

`(temp_hi + temp_lo) / 2` — деление целых, дробная часть отбрасывается: для 37 и 54 получится 45, а не 45.5.

У Hayward нет записи в `cities`, поэтому `LEFT JOIN` оставит его с `NULL` в `location`, а обычный `JOIN` выкинет:

```sql
SELECT w.city, w.temp_lo, c.location
FROM weather AS w
LEFT JOIN cities AS c ON w.city = c.name;
```

Подробнее о соединениях — в заметке [JOIN и NULL](joins-and-null.md).

## UPDATE и DELETE

```sql
UPDATE weather
SET temp_hi = temp_hi - 2, temp_lo = temp_lo - 2
WHERE date > '1994-11-28';

DELETE FROM weather WHERE city = 'Hayward';
```

> **Ловушка.** `UPDATE` или `DELETE` без `WHERE` затрагивает все строки таблицы. Перед массовым изменением запускаю
> тот же `WHERE` в `SELECT count(*)` и выполняю изменение внутри транзакции (`BEGIN; ... ; COMMIT;`), чтобы можно было
> сделать `ROLLBACK`. Про транзакции — в заметке [транзакции и уровни изоляции](transactions-and-isolation.md).

## Источники

- [PostgreSQL Tutorial: The SQL Language](https://www.postgresql.org/docs/current/tutorial-sql.html)
- [PostgreSQL: Geometric Types (point)](https://www.postgresql.org/docs/current/datatype-geometric.html)
