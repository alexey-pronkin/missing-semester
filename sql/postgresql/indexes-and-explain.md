# Индексы и EXPLAIN ANALYZE

Какие индексы бывают в PostgreSQL, как выбрать порядок колонок в составном индексе и почему планировщик иногда
индекс не использует. Планы ниже получены на PostgreSQL 17.12 на таблице из 300 тыс. заказов; на других данных и версиях
планы могут отличаться, поэтому любое решение про индекс проверяю через `EXPLAIN ANALYZE` на реальных объёмах.

## Тестовая таблица

```sql
CREATE TABLE orders (
    order_id   bigint PRIMARY KEY,
    user_id    int NOT NULL,
    status     text NOT NULL,          -- 'pending' у 2% строк, 'done' у остальных
    created_at timestamptz NOT NULL,
    total      numeric(10, 2),
    tags       text[],
    meta       jsonb
);
-- 300 000 строк, 10 000 пользователей, затем VACUUM ANALYZE orders;
```

## EXPLAIN и EXPLAIN ANALYZE

| Команда | Что делает |
|---|---|
| `EXPLAIN query` | показывает план и оценки планировщика, запрос не выполняет |
| `EXPLAIN ANALYZE query` | выполняет запрос и показывает реальное время и число строк |
| `EXPLAIN (ANALYZE, BUFFERS) query` | плюс сколько страниц прочитано из кеша (`shared hit`) и с диска (`read`) |

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM orders WHERE user_id = 42 ORDER BY created_at DESC LIMIT 10;
```

```text
Limit  (cost=0.42..41.91 rows=10 width=79) (actual time=0.235..0.243 rows=10 loops=1)
  Buffers: shared hit=13
  ->  Index Scan Backward using orders_user_created_idx on orders  (cost=0.42..124.88 rows=30 width=79) (actual time=0.234..0.243 rows=10 loops=1)
        Index Cond: (user_id = 42)
        Buffers: shared hit=13
Planning Time: 0.039 ms
Execution Time: 0.247 ms
```

Как читать:

- План читается изнутри наружу: самый вложенный узел выполняется первым.
- `cost=начало..конец` — оценка в условных единицах, `rows` — ожидаемое число строк; `actual ... rows` — реальное.
  Если ожидание и реальность расходятся на порядки, статистика устарела или планировщик ошибся: начинаю с `ANALYZE таблица`.
- `loops` — сколько раз узел выполнялся; время и строки в `actual` указаны на одну итерацию.
- `Filter` после `Index Cond` и `Rows Removed by Filter` — строки, которые индекс не отсёк, а пришлось отбрасывать после чтения.

> **Ловушка.** `EXPLAIN ANALYZE` действительно выполняет запрос. Для `UPDATE` и `DELETE` оборачиваю его в транзакцию:
> `BEGIN; EXPLAIN ANALYZE DELETE ...; ROLLBACK;`

Основные узлы чтения:

| Узел | Что происходит | Когда выбирается |
|---|---|---|
| `Seq Scan` | чтение всей таблицы | нет подходящего индекса или нужна большая доля строк |
| `Index Scan` | индекс, потом строка из таблицы для каждого совпадения | мало строк, нужен порядок индекса |
| `Index Only Scan` | всё нужное есть в индексе, таблицу не трогаем | индекс покрывает запрос, visibility map свежая |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | сначала собрать битовую карту страниц, потом прочитать их по порядку | средняя доля строк, комбинация индексов через `BitmapOr` / `BitmapAnd` |

## B-tree

Индекс по умолчанию (`CREATE INDEX ... ON t (col)`). Поддерживает `=`, `<`, `>`, `BETWEEN`, `IN`, `IS NULL`,
сортировку `ORDER BY` в обе стороны и префиксный `LIKE 'abc%'` (с оговоркой ниже). Первичный ключ и `UNIQUE` создают B-tree автоматически.

> **Ловушка.** Внешний ключ индекс **не** создаёт. `orders.user_id REFERENCES users` без отдельного индекса означает
> `Seq Scan` по `orders` при каждом `DELETE` пользователя и при JOIN по этому ключу. Индекс на ссылающуюся колонку создаю сам.

## Составной индекс и порядок колонок

Индекс `(user_id, created_at)` отсортирован сначала по `user_id`, внутри него — по `created_at`, как телефонный справочник
по фамилии и имени. Отсюда правило левого префикса:

| Запрос | Использует `(user_id, created_at)`? | План на PostgreSQL 17 |
|---|---|---|
| `WHERE user_id = 42` | да | `Index Scan` или `Bitmap Index Scan`, по оценке числа строк |
| `WHERE user_id = 42 ORDER BY created_at DESC LIMIT 10` | да, и без сортировки | `Index Scan Backward` + `Limit` |
| `WHERE user_id = 42 AND created_at > now() - interval '30 days'` | да, оба условия в `Index Cond` | `Bitmap Index Scan` |
| `WHERE created_at > now() - interval '1 day'` | нет: нет условия на первую колонку | `Parallel Seq Scan` |

Как выбираю порядок:

1. Сначала колонки с условием равенства (`=`, `IN`), потом колонка с диапазоном или сортировкой.
   После первого диапазона следующие колонки уже не сужают поиск по индексу, а только фильтруют.
2. Среди равенств — те, по которым фильтрует больше всего запросов; селективность важна меньше, чем покрытие запросов.
3. Индекс `(a, b)` заменяет отдельный индекс `(a)`, но не `(b)`.

В PostgreSQL 18 появился skip scan для B-tree: индекс `(a, b)` может помогать и запросам только по `b`, если у `a` мало
различных значений. ⚠️ не проверено: я проверял на 17-й версии, где этого нет.

## Частичный индекс

Индекс только по строкам, удовлетворяющим условию. Он меньше и быстрее обновляется. Классика — очередь необработанных записей,
которых мало по сравнению со всей таблицей:

```sql
CREATE INDEX orders_pending_idx ON orders (created_at) WHERE status = 'pending';

-- использует orders_pending_idx: условие запроса совпадает с условием индекса
SELECT order_id FROM orders WHERE status = 'pending' ORDER BY created_at LIMIT 100;
```

Ещё применения: уникальность среди «живых» строк — `CREATE UNIQUE INDEX ... ON users (email) WHERE deleted_at IS NULL`.

## Покрывающий индекс: INCLUDE

`INCLUDE` добавляет колонки в листья индекса без участия в сортировке. Если в индексе есть всё, что нужно запросу,
PostgreSQL читает только индекс:

```sql
CREATE INDEX orders_user_incl ON orders (user_id) INCLUDE (total);

EXPLAIN SELECT user_id, total FROM orders WHERE user_id = 42;
-- Index Only Scan using orders_user_incl on orders
```

`Index Only Scan` работает, только если страницы таблицы отмечены в visibility map как полностью видимые; её обновляет `VACUUM`.
Если в плане `Heap Fetches` близко к числу строк, выгоды нет: стоит проверить автовакуум.

## Индекс по выражению

Если в `WHERE` колонка обёрнута в функцию, обычный индекс по колонке не подходит, нужен индекс по тому же выражению:

```sql
CREATE INDEX users_email_lower ON users (lower(email));
SELECT * FROM users WHERE lower(email) = 'a@example.com';  -- Index Scan using users_email_lower
```

## GIN: jsonb, массивы, полнотекстовый поиск

GIN (generalized inverted index) хранит для каждого элемента (ключа jsonb, элемента массива, лексемы) список строк, где он встречается.

```sql
CREATE INDEX orders_meta_gin ON orders USING gin (meta);   -- операторы @>, ?, ?|, ?&
CREATE INDEX orders_tags_gin ON orders USING gin (tags);   -- операторы @>, <@, &&

SELECT count(*) FROM orders WHERE meta @> '{"src": "web"}';  -- Bitmap Index Scan on orders_meta_gin
SELECT count(*) FROM orders WHERE tags @> ARRAY['t3'];       -- Bitmap Index Scan on orders_tags_gin
```

- `USING gin (meta jsonb_path_ops)` даёт индекс меньше и быстрее, но поддерживает только `@>` (и jsonpath-операторы `@?`, `@@`).
- GIN не помогает `meta->>'src' = 'web'`: для такого запроса нужен B-tree по выражению `((meta->>'src'))` или переписать условие через `@>`.
- GIN дороже обновлять, чем B-tree; для таблиц с частыми записями смотрю на параметр `fastupdate` и размер pending list.

## Когда индекс не используется

| Причина | Пример | Что делать |
|---|---|---|
| Функция или выражение над колонкой | `WHERE user_id + 0 = 42`, `WHERE date(created_at) = ...` | индекс по выражению или переписать в диапазон: `created_at >= d AND created_at < d + 1` |
| Приведение типа колонки | `WHERE user_id::text = '42'` | сравнивать с литералом нужного типа |
| `LIKE` с `%` в начале | `LIKE '%123'` | триграммный индекс `pg_trgm` (GIN) или полнотекстовый поиск |
| `LIKE 'abc%'` при не-C локали | `en_US.utf8`: обычный B-tree не подходит | индекс с `text_pattern_ops` или `COLLATE "C"` |
| Нет условия на первую колонку составного индекса | `(user_id, created_at)` и `WHERE created_at > ...` | отдельный индекс или другой порядок колонок |
| Условие выбирает большую долю таблицы | `WHERE status = 'done'` (98% строк) | так и должно быть: `Seq Scan` дешевле |
| Таблица маленькая | несколько страниц | так и должно быть |
| Устаревшая статистика | оценка `rows` сильно отличается от `actual` | `ANALYZE`, при перекосе — `ALTER TABLE ... SET STATISTICS` |
| `OR` по разным колонкам | `user_id = 42 OR order_id = 5` | обычно работает через `BitmapOr`, если есть индекс на каждую колонку |

Всё в таблице проверено планами на PostgreSQL 17, включая `pg_trgm`: после
`CREATE INDEX ... USING gin (name gin_trgm_ops)` запрос `LIKE '%12345'` пошёл через `Bitmap Index Scan`.

## Цена индексов

- Каждый индекс замедляет `INSERT` / `UPDATE` / `DELETE` и занимает место. `UPDATE` проиндексированной колонки
  отключает HOT-обновление (обновление без записи в индексы).
- Неиспользуемые индексы ищу так: `SELECT indexrelname, idx_scan FROM pg_stat_user_indexes ORDER BY idx_scan;`
  (счётчик сбрасывается при `pg_stat_reset`, и на репликах статистика своя).
- На живой базе индекс создаю через `CREATE INDEX CONCURRENTLY`: он не блокирует запись, но дольше строится
  и не работает внутри транзакции. Если он упал, остаётся невалидный индекс, его нужно удалить и создать заново.

## Источники

- [PostgreSQL: Indexes](https://www.postgresql.org/docs/current/indexes.html)
- [PostgreSQL: Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html)
- [PostgreSQL: Partial Indexes](https://www.postgresql.org/docs/current/indexes-partial.html)
- [PostgreSQL: Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html)
- [PostgreSQL: Operator Classes (text_pattern_ops)](https://www.postgresql.org/docs/current/indexes-opclass.html)
- [PostgreSQL: GIN Indexes, jsonb indexing](https://www.postgresql.org/docs/current/datatype-json.html#JSON-INDEXING)
- [PostgreSQL: Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html)
- [PostgreSQL 18 Release Notes (skip scan)](https://www.postgresql.org/docs/18/release-18.html)
- [Use The Index, Luke](https://use-the-index-luke.com/)
