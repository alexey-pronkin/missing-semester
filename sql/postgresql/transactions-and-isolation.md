# Транзакции и уровни изоляции в PostgreSQL

Что гарантирует транзакция, какие аномалии допускает каждый уровень изоляции и чем PostgreSQL отличается от стандарта SQL.
В конце — блокировки строк и очередь задач на `SELECT ... FOR UPDATE SKIP LOCKED`.
Сценарии с двумя сессиями ниже я прогнал на PostgreSQL 17.12.

## Транзакция

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;  -- или ROLLBACK, чтобы отменить всё
```

ACID: атомарность (всё или ничего), согласованность (ограничения выполняются), изоляция (параллельные транзакции
не мешают друг другу в объёме, который задаёт уровень изоляции), долговечность (после `COMMIT` данные переживут сбой).

Без `BEGIN` каждый запрос — отдельная транзакция (autocommit). Уровень задаётся при старте:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
-- или
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
```

По умолчанию в PostgreSQL — `READ COMMITTED`.

## MVCC в двух словах

PostgreSQL не перезаписывает строку на месте: `UPDATE` создаёт новую версию, старая остаётся, пока её может видеть
какая-то транзакция. Каждый запрос (или транзакция, в зависимости от уровня) работает со снимком (snapshot) данных.
Отсюда два следствия:

- читатели не блокируют писателей, а писатели — читателей;
- старые версии убирает `VACUUM`, и долгая открытая транзакция мешает ему, раздувая таблицы.

## Аномалии

| Аномалия | Что происходит |
|---|---|
| Грязное чтение (dirty read) | читаю данные, которые другая транзакция ещё не закоммитила (и может откатить) |
| Неповторяемое чтение (non-repeatable read) | читаю строку дважды и получаю разные значения: между чтениями её изменили и закоммитили |
| Фантомное чтение (phantom read) | повторяю запрос с условием и получаю другой набор строк: кто-то вставил или удалил подходящие |
| Аномалия сериализации (serialization anomaly) | результат параллельных транзакций невозможно получить ни при каком последовательном порядке их выполнения |
| Потерянное обновление (lost update) | две транзакции читают значение, обе пишут своё, одна запись теряется (в стандарте не выделена отдельно) |

## Уровни изоляции: стандарт и PostgreSQL

| Уровень | Dirty read | Non-repeatable read | Phantom read | Serialization anomaly |
|---|---|---|---|---|
| Read Uncommitted | по стандарту возможно, **в PG нет** | возможно | возможно | возможно |
| Read Committed | нет | возможно | возможно | возможно |
| Repeatable Read | нет | нет | по стандарту возможно, **в PG нет** | возможно |
| Serializable | нет | нет | нет | нет |

Особенности PostgreSQL:

- **Read Uncommitted ведёт себя как Read Committed.** Грязного чтения в PostgreSQL нет вообще.
- **Read Committed**: снимок берётся на каждый запрос. Два `SELECT` в одной транзакции могут увидеть разные данные.
- **Repeatable Read — это snapshot isolation**: снимок берётся один раз, на первом запросе транзакции. Фантомов нет,
  но возможен write skew (см. ниже). Если строку, которую транзакция хочет изменить, уже изменила и закоммитила другая,
  транзакция падает с ошибкой `could not serialize access due to concurrent update` (SQLSTATE `40001`).
- **Serializable** — Serializable Snapshot Isolation (SSI): поверх снимка PostgreSQL отслеживает зависимости
  чтения и записи и откатывает одну из транзакций, если их результат не сериализуем.

> **Ловушка.** На уровнях Repeatable Read и Serializable ошибка `40001` — штатная ситуация, а не баг.
> Приложение обязано повторить транзакцию целиком (с повторным чтением данных), обычно с ограниченным числом попыток.

### Проверка: Read Uncommitted не видит незакоммиченное

| Сессия A | Сессия B |
|---|---|
| `BEGIN ISOLATION LEVEL READ UNCOMMITTED;` | |
| `UPDATE acc SET balance = 999 WHERE id = 2;` | |
| | `BEGIN ISOLATION LEVEL READ UNCOMMITTED;` |
| | `SELECT balance FROM acc WHERE id = 2;` → `100`, не `999` |
| `ROLLBACK;` | |

### Проверка: Repeatable Read держит снимок

| Сессия A (Repeatable Read) | Сессия B (autocommit) |
|---|---|
| `SELECT sum(balance), count(*) FROM acc;` → `200, 2` | |
| | `UPDATE acc SET balance = 0 WHERE id = 1;` |
| | `INSERT INTO acc VALUES (3, 100);` |
| `SELECT sum(balance), count(*) FROM acc;` → снова `200, 2`: нет ни неповторяемого чтения, ни фантома | |
| `UPDATE acc SET balance = balance - 10 WHERE id = 1;` → `ERROR: could not serialize access due to concurrent update` | |

На Read Committed второй `SELECT` вернул бы `200, 3` (с учётом нового счёта и обнулённого баланса), а `UPDATE` прошёл бы
по свежей версии строки.

### Проверка: write skew на Repeatable Read

Правило: на дежурстве должен оставаться хотя бы один врач. Обе транзакции проверяют правило и снимают с дежурства разных врачей.

| Сессия A | Сессия B |
|---|---|
| `SELECT count(*) FROM doctors WHERE on_call;` → `2` | |
| | `SELECT count(*) FROM doctors WHERE on_call;` → `2` |
| | `UPDATE doctors SET on_call = false WHERE name = 'bob';` |
| `UPDATE doctors SET on_call = false WHERE name = 'alice';` | |
| `COMMIT;` | |
| | `COMMIT;` |

- **Repeatable Read**: обе транзакции закоммитились, дежурных врачей `0`. Они меняли разные строки, конфликта записи не было.
- **Serializable**: вторая транзакция упала на `COMMIT` с `could not serialize access due to read/write dependencies among transactions`,
  дежурный остался `1`.

Без Serializable такую проверку делают через блокировку: `SELECT ... FOR UPDATE` на строки, от которых зависит решение,
или ограничение в схеме.

## Потерянное обновление

```sql
-- безопасно на любом уровне: чтение и запись в одном атомарном UPDATE
UPDATE products SET stock = stock - 1 WHERE product_id = 42 AND stock > 0;
```

Опасно «прочитать в приложении, посчитать, записать»: на Read Committed две транзакции прочитают `stock = 5`
и обе запишут `4`. Варианты защиты:

| Способ | Как |
|---|---|
| Атомарный `UPDATE` | вычисление внутри SQL, как выше |
| Пессимистичная блокировка | `SELECT ... FOR UPDATE`, затем `UPDATE` в той же транзакции |
| Оптимистичная блокировка | колонка `version`: `UPDATE ... SET version = version + 1 WHERE id = $1 AND version = $2`, 0 обновлённых строк — конфликт |
| Repeatable Read / Serializable | вторая транзакция получит `40001`, приложение повторит её |

## Блокировки строк: SELECT ... FOR UPDATE

| Режим | Что блокирует |
|---|---|
| `FOR UPDATE` | строку от изменения, удаления и других `FOR UPDATE` / `FOR SHARE` |
| `FOR NO KEY UPDATE` | то же, но не мешает `FOR KEY SHARE` (вставкам в таблицы с внешним ключом на эту строку) |
| `FOR SHARE` | от изменения, но другие тоже могут взять `FOR SHARE` |
| `FOR KEY SHARE` | только от удаления и изменения ключа |

Модификаторы: `NOWAIT` — сразу ошибка, если строка занята; `SKIP LOCKED` — пропустить занятые строки.
Блокировка держится до конца транзакции. Чтобы не ловить deadlock, все транзакции должны брать блокировки в одном
порядке (например, по возрастанию `id`).

## Очередь задач на SKIP LOCKED

Несколько воркеров забирают задачи из одной таблицы и не мешают друг другу:

```sql
CREATE TABLE jobs (
    id         bigserial PRIMARY KEY,
    status     text NOT NULL DEFAULT 'new',
    payload    jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX jobs_new_idx ON jobs (id) WHERE status = 'new';  -- частичный индекс по необработанным

-- воркер
BEGIN;
SELECT id, payload
FROM jobs
WHERE status = 'new'
ORDER BY id
LIMIT 10
FOR UPDATE SKIP LOCKED;
-- ... обработка ...
UPDATE jobs SET status = 'done' WHERE id = ANY($1);
COMMIT;
```

Проверка на двух сессиях: пока воркер 1 держит транзакцию с задачами `1, 2`, воркер 2 тем же запросом сразу получает `3, 4`,
без ожидания. Без `SKIP LOCKED` воркер 2 ждал бы освобождения строк `1, 2`.

Если обработка долгая, транзакцию лучше не держать открытой: в одном запросе пометить задачи как взятые и закоммитить,
а «зависшие» задачи возвращать по таймауту.

```sql
UPDATE jobs SET status = 'processing'
WHERE id IN (
    SELECT id FROM jobs
    WHERE status = 'new'
    ORDER BY id
    LIMIT 10
    FOR UPDATE SKIP LOCKED
)
RETURNING id, payload;
```

> **Ловушка.** `SKIP LOCKED` даёт несогласованное представление данных: запрос просто не видит занятые строки.
> Для очередей это и нужно, для отчётов и проверок бизнес-правил — нет.

## Практика

- Транзакции короткие: никаких сетевых вызовов и ожидания пользователя внутри `BEGIN ... COMMIT`.
- Таймауты: `statement_timeout`, `lock_timeout`, `idle_in_transaction_session_timeout`, чтобы забытая транзакция
  не держала блокировки и не мешала `VACUUM`.
- Долгие транзакции видно в `pg_stat_activity` (`state = 'idle in transaction'`, `xact_start`), ожидания блокировок —
  через `pg_blocking_pids(pid)`.
- Для координации вне строк таблиц есть advisory locks: `pg_advisory_xact_lock(key)`.

## Источники

- [PostgreSQL: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL: Explicit Locking (row-level locks)](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL: SELECT, The Locking Clause (SKIP LOCKED)](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)
- [PostgreSQL: Concurrency Control, MVCC](https://www.postgresql.org/docs/current/mvcc-intro.html)
- [Martin Kleppmann. Designing Data-Intensive Applications, глава 7 «Transactions»](https://dataintensive.net/)
