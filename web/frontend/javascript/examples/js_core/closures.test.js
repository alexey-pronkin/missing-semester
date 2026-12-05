// Замыкание: функция помнит переменные лексического окружения, где её создали.
import { test } from 'node:test';
import assert from 'node:assert/strict';

function makeCounter() {
  let count = 0; // недоступна снаружи: приватное состояние
  return {
    inc: () => ++count,
    get: () => count,
  };
}

test('у каждого вызова фабрики своё окружение', () => {
  const a = makeCounter();
  const b = makeCounter();
  a.inc();
  a.inc();
  b.inc();
  assert.equal(a.get(), 2);
  assert.equal(b.get(), 1);
  assert.equal(a.count, undefined);
});

test('var в цикле: одна переменная на все итерации', () => {
  const fns = [];
  for (var i = 0; i < 3; i++) fns.push(() => i);
  assert.deepEqual(fns.map((f) => f()), [3, 3, 3]);
});

test('let в цикле: новая привязка на каждую итерацию', () => {
  const fns = [];
  for (let i = 0; i < 3; i++) fns.push(() => i);
  assert.deepEqual(fns.map((f) => f()), [0, 1, 2]);
});

test('замыкание держит ссылку на переменную, а не копию значения', () => {
  let x = 1;
  const read = () => x;
  x = 2;
  assert.equal(read(), 2);
});

test('мемоизация на замыкании', () => {
  let calls = 0;
  const memo = (fn) => {
    const cache = new Map();
    return (n) => {
      if (!cache.has(n)) cache.set(n, fn(n));
      return cache.get(n);
    };
  };
  const square = memo((n) => (calls++, n * n));
  square(4);
  square(4);
  assert.equal(square(4), 16);
  assert.equal(calls, 1);
});
