// Типы, null/undefined, == и ===, неявное приведение типов.
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('typeof: 8 типов и известные странности', () => {
  assert.equal(typeof 1, 'number');
  assert.equal(typeof 1n, 'bigint');
  assert.equal(typeof 'a', 'string');
  assert.equal(typeof true, 'boolean');
  assert.equal(typeof undefined, 'undefined');
  assert.equal(typeof Symbol(), 'symbol');
  assert.equal(typeof {}, 'object');
  assert.equal(typeof null, 'object'); // историческая ошибка, исправлять не будут
  assert.equal(typeof [], 'object'); // массив проверяют через Array.isArray
  assert.equal(typeof (() => {}), 'function'); // функция — тоже объект
  assert.equal(typeof NaN, 'number');
});

test('null и undefined', () => {
  let notAssigned;
  assert.equal(notAssigned, undefined); // не присвоено
  assert.equal({}.missing, undefined); // нет свойства
  assert.equal((() => {})(), undefined); // функция ничего не вернула
  assert.equal(JSON.stringify({ a: undefined, b: null }), '{"b":null}');
  assert.equal(Number(null), 0);
  assert.ok(Number.isNaN(Number(undefined)));
  // Параметр по умолчанию срабатывает на undefined, но не на null.
  const f = (x = 'default') => x;
  assert.equal(f(undefined), 'default');
  assert.equal(f(null), null);
});

test('=== сравнивает без приведения типов', () => {
  assert.equal(1 === 1, true);
  assert.equal(1 === '1', false);
  assert.equal(NaN === NaN, false);
  assert.equal(+0 === -0, true);
  assert.equal(Object.is(NaN, NaN), true);
  assert.equal(Object.is(+0, -0), false);
  assert.equal({} === {}, false); // объекты сравниваются по ссылке
});

test('таблица == (нестрогое сравнение)', () => {
  const table = [
    // [a, b, a == b]
    [1, '1', true], // строка -> число
    [0, '', true], // '' -> 0
    [0, '0', true],
    ['', '0', false], // обе строки: сравниваются как строки
    [true, 1, true], // boolean -> число
    [true, '1', true],
    [true, 'true', false], // true -> 1, 'true' -> NaN
    [false, 'false', false],
    [null, undefined, true], // особое правило
    [null, 0, false], // null == только null и undefined
    [undefined, 0, false],
    [null, false, false],
    [NaN, NaN, false],
    [[], false, true], // [] -> '' -> 0, false -> 0
    [[], '', true],
    [[0], false, true],
    [[1, 2], '1,2', true], // массив -> строка через toString
    [{}, '[object Object]', true],
    ['\n', 0, true], // пробельная строка -> 0
  ];
  for (const [a, b, expected] of table) {
    assert.equal(a == b, expected, `${JSON.stringify(a)} == ${JSON.stringify(b)}`);
  }
});

test('x == null — единственный полезный случай ==', () => {
  const isNil = (x) => x == null;
  assert.deepEqual([null, undefined, 0, '', false, NaN].map(isNil), [true, true, false, false, false, false]);
});

test('приведение в арифметике и конкатенации', () => {
  assert.equal(1 + '2', '12'); // + со строкой — конкатенация
  assert.equal('3' - 1, 2); // остальные операторы приводят к числу
  assert.equal('3' * '4', 12);
  assert.equal(true + 1, 2);
  assert.equal([] + [], '');
  assert.equal([] + {}, '[object Object]');
  assert.equal(+'', 0);
  assert.equal(+' 42 ', 42);
  assert.ok(Number.isNaN(+'42px'));
  assert.equal(parseInt('42px', 10), 42);
  assert.equal(null + 1, 1);
  assert.ok(Number.isNaN(undefined + 1));
});

test('объект в примитив: Symbol.toPrimitive, затем valueOf/toString', () => {
  const money = {
    [Symbol.toPrimitive](hint) {
      return hint === 'string' ? '100 RUB' : 100;
    },
  };
  assert.equal(`${money}`, '100 RUB');
  assert.equal(money * 2, 200);
  assert.equal(money + 1, 101); // hint 'default' -> число
});

test('Boolean(): ровно 8 ложных значений', () => {
  const falsy = [false, 0, -0, 0n, '', null, undefined, NaN];
  assert.ok(falsy.every((v) => !v));
  const truthy = ['0', 'false', ' ', [], {}, () => {}, -1, Infinity, new Boolean(false)];
  assert.ok(truthy.every((v) => !!v));
});
