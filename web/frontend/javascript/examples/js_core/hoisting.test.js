// Всплытие (hoisting): объявления обрабатываются до выполнения кода области видимости.
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('var всплывает и равна undefined до присваивания', () => {
  assert.equal(v, undefined);
  var v = 1;
  assert.equal(v, 1);
});

test('function declaration всплывает целиком', () => {
  assert.equal(declared(), 'ok');
  function declared() {
    return 'ok';
  }
});

test('function expression через var: переменная есть, функции ещё нет', () => {
  assert.throws(() => expr(), TypeError); // expr is not a function
  var expr = function () {};
});

test('let/const/class всплывают, но до объявления находятся в TDZ', () => {
  assert.throws(() => l, ReferenceError); // Cannot access 'l' before initialization
  assert.throws(() => c, ReferenceError);
  assert.throws(() => new K(), ReferenceError);
  let l = 1;
  const c = 2;
  class K {}
  assert.equal(l + c, 3);
});

test('TDZ затеняет внешнюю переменную с тем же именем', () => {
  const name = 'outer';
  {
    assert.throws(() => name, ReferenceError); // внешняя name не видна: блок уже знает свою
    const name = 'inner';
    assert.equal(name, 'inner');
  }
  assert.equal(name, 'outer');
});

test('typeof не спасает от TDZ, но спасает от необъявленной переменной', () => {
  assert.equal(typeof notDeclaredAnywhere, 'undefined');
  assert.throws(() => typeof later, ReferenceError);
  let later;
});

test('var видна во всей функции, let только в блоке', () => {
  {
    var fnScoped = 1;
    let blockScoped = 2;
  }
  assert.equal(fnScoped, 1);
  assert.equal(typeof blockScoped, 'undefined');
});
