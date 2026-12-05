// Промис: pending -> fulfilled | rejected, состояние меняется один раз.
import { test } from 'node:test';
import assert from 'node:assert/strict';

const ok = (value, ms) => new Promise((resolve) => setTimeout(resolve, ms, value));
const fail = (msg, ms) => new Promise((_, reject) => setTimeout(reject, ms, new Error(msg)));

test('состояние меняется один раз', async () => {
  const p = new Promise((resolve, reject) => {
    resolve(1);
    reject(new Error('ignored'));
    resolve(2);
  });
  assert.equal(await p, 1);
});

test('then возвращает новый промис; throw внутри превращается в reject', async () => {
  const result = await Promise.resolve(1)
    .then((x) => x + 1)
    .then(() => {
      throw new Error('boom');
    })
    .then(() => 'skipped')
    .catch((e) => `caught ${e.message}`)
    .finally(() => 'finally не меняет значение');
  assert.equal(result, 'caught boom');
});

test('Promise.all: значения в порядке аргументов, а не завершения', async () => {
  assert.deepEqual(await Promise.all([ok('slow', 20), ok('fast', 1), 'plain']), ['slow', 'fast', 'plain']);
});

test('Promise.all: отклоняется на первой ошибке', async () => {
  await assert.rejects(Promise.all([ok('a', 20), fail('b', 1)]), { message: 'b' });
});

test('Promise.allSettled: ждёт всех и никогда не отклоняется', async () => {
  const res = await Promise.allSettled([ok('a', 5), fail('b', 1)]);
  assert.deepEqual(res[0], { status: 'fulfilled', value: 'a' });
  assert.equal(res[1].status, 'rejected');
  assert.equal(res[1].reason.message, 'b');
});

test('Promise.race: первый завершившийся, успех или ошибка', async () => {
  assert.equal(await Promise.race([ok('slow', 20), ok('fast', 1)]), 'fast');
  await assert.rejects(Promise.race([ok('slow', 20), fail('fast error', 1)]), { message: 'fast error' });
});

test('Promise.race для таймаута', async () => {
  const timeout = (ms) => new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), ms));
  await assert.rejects(Promise.race([ok('late', 50), timeout(5)]), { message: 'timeout' });
});

test('Promise.any: первый успешный; ошибки игнорирует', async () => {
  assert.equal(await Promise.any([fail('a', 1), ok('b', 10)]), 'b');
});

test('Promise.any: все упали -> AggregateError со всеми причинами', async () => {
  await assert.rejects(Promise.any([fail('a', 1), fail('b', 2)]), (err) => {
    assert.ok(err instanceof AggregateError);
    assert.deepEqual(err.errors.map((e) => e.message), ['a', 'b']);
    return true;
  });
});

test('пустые массивы', async () => {
  assert.deepEqual(await Promise.all([]), []);
  assert.deepEqual(await Promise.allSettled([]), []);
  await assert.rejects(Promise.any([]), AggregateError);
  // Promise.race([]) навсегда остаётся pending.
});

test('последовательно vs параллельно', async () => {
  const log = [];
  const job = async (name) => {
    log.push(`start ${name}`);
    await ok(null, 1);
    log.push(`end ${name}`);
  };

  for (const name of ['a', 'b']) await job(name); // await в цикле: строго по очереди
  assert.deepEqual(log, ['start a', 'end a', 'start b', 'end b']);

  log.length = 0;
  await Promise.all(['a', 'b'].map(job)); // все запущены сразу, ждём вместе
  assert.deepEqual(log.slice(0, 2), ['start a', 'start b']);
});
