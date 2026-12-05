// Каррирование: f(a, b, c) -> f(a)(b)(c). Частичное применение: фиксируем часть аргументов.
import { test } from 'node:test';
import assert from 'node:assert/strict';

function curry(fn) {
  return function curried(...args) {
    if (args.length >= fn.length) return fn.apply(this, args);
    return (...more) => curried.apply(this, [...args, ...more]);
  };
}

const sum3 = (a, b, c) => a + b + c;

test('curry позволяет передавать аргументы по одному и группами', () => {
  const s = curry(sum3);
  assert.equal(s(1)(2)(3), 6);
  assert.equal(s(1, 2)(3), 6);
  assert.equal(s(1)(2, 3), 6);
  assert.equal(s(1, 2, 3), 6);
});

test('промежуточные функции переиспользуются', () => {
  const log = curry((level, scope, msg) => `[${level}] ${scope}: ${msg}`);
  const error = log('ERROR');
  const dbError = error('db');
  assert.equal(dbError('timeout'), '[ERROR] db: timeout');
  assert.equal(error('api')('500'), '[ERROR] api: 500');
});

test('fn.length не учитывает rest и параметры по умолчанию', () => {
  assert.equal(((a, b = 1) => 0).length, 1);
  assert.equal(((...args) => 0).length, 0);
  // Поэтому curry для такой функции вызывает её сразу.
  assert.equal(curry((...xs) => xs.length)(), 0);
});

test('бесконечное каррирование до пустого вызова', () => {
  const add = (a) => (b) => (b === undefined ? a : add(a + b));
  assert.equal(add(1)(2)(3)(), 6);
});
