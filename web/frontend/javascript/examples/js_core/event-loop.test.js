// Порядок выполнения: синхронный код -> все микрозадачи -> одна макрозадача -> снова микрозадачи.
import { test } from 'node:test';
import assert from 'node:assert/strict';

const tick = (ms = 5) => new Promise((resolve) => setTimeout(resolve, ms));

test('синхронный код, затем микрозадачи, затем таймер', async () => {
  const log = [];
  log.push('sync 1');
  setTimeout(() => log.push('timeout'), 0);
  Promise.resolve()
    .then(() => log.push('then 1'))
    .then(() => log.push('then 2')); // ставится в очередь только после then 1
  queueMicrotask(() => log.push('microtask'));
  log.push('sync 2');

  await tick();
  assert.deepEqual(log, ['sync 1', 'sync 2', 'then 1', 'microtask', 'then 2', 'timeout']);
});

test('микрозадачи выполняются между двумя таймерами', async () => {
  const log = [];
  setTimeout(() => {
    log.push('timeout 1');
    Promise.resolve().then(() => log.push('micro from timeout 1'));
  }, 0);
  setTimeout(() => log.push('timeout 2'), 0);

  await tick();
  // Node >= 11 ведёт себя как браузер: очередь микрозадач опустошается после каждой макрозадачи.
  assert.deepEqual(log, ['timeout 1', 'micro from timeout 1', 'timeout 2']);
});

test('async-функция синхронна до первого await', async () => {
  const log = [];
  async function work() {
    log.push('async start');
    await null; // остаток функции уходит в микрозадачу
    log.push('after await');
  }
  work();
  log.push('after call');

  await tick();
  assert.deepEqual(log, ['async start', 'after call', 'after await']);
});

test('executor промиса выполняется синхронно', () => {
  const log = [];
  new Promise((resolve) => {
    log.push('executor');
    resolve();
  });
  log.push('after new Promise');
  assert.deepEqual(log, ['executor', 'after new Promise']);
});
