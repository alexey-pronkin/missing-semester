// Логические операторы возвращают один из операндов, а не обязательно boolean.
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('!! приводит к boolean', () => {
  assert.equal(!!10, true);
  assert.equal(!!0, false);
  assert.equal(!!'abc', true);
  assert.equal(!!'', false);
  assert.equal(!!undefined, false);
  assert.equal(!!{}, true); // пустой объект истинный
  assert.equal(!![], true); // пустой массив тоже
});

test('&& возвращает первый ложный операнд или последний', () => {
  assert.equal(undefined && true, undefined);
  assert.equal('' && false, '');
  assert.equal(false && true, false);
  assert.equal(true && 'abc', 'abc');
  assert.equal('abc' && true, true);
});

test('|| возвращает первый истинный операнд или последний', () => {
  assert.equal('abc' || true, 'abc');
  assert.equal('' || 'default value', 'default value');
  assert.equal(0 || null, null);
});

test('?? подставляет значение только для null и undefined', () => {
  assert.equal(0 || 10, 10); // 0 потерян: частая ошибка
  assert.equal(0 ?? 10, 0);
  assert.equal('' ?? 'x', '');
  assert.equal(false ?? true, false);
  assert.equal(null ?? 'x', 'x');
  assert.equal(undefined ?? 'x', 'x');
});

test('?? нельзя смешивать с || и && без скобок', () => {
  assert.throws(() => new Function('return null || undefined ?? 1'), SyntaxError);
  assert.equal((null || undefined) ?? 1, 1);
});

test('короткое замыкание: правая часть не вычисляется', () => {
  let calls = 0;
  const sideEffect = () => ++calls;
  false && sideEffect();
  true || sideEffect();
  'set' ?? sideEffect();
  assert.equal(calls, 0);
  true && sideEffect(); // «условный вызов без if»
  assert.equal(calls, 1);
});

test('?. обрывает всю цепочку на null/undefined', () => {
  const user = { profile: null, greet() { return 'hi'; } };
  assert.equal(user.profile?.address.city, undefined); // .address.city уже не вычисляется
  assert.throws(() => user.profile.address, TypeError);
  assert.equal(user.missing?.(), undefined);
  assert.equal(user.greet?.(), 'hi');
  const arr = null;
  assert.equal(arr?.[0], undefined);
  assert.equal(user.profile?.x ?? 'fallback', 'fallback');
});

test('логическое присваивание ||=, &&=, ??=', () => {
  const opts = { retries: 0, name: '', timeout: undefined };
  opts.retries ||= 3; // 0 ложный -> перезаписан
  opts.name ??= 'anon'; // '' не nullish -> не тронут
  opts.timeout ??= 1000;
  assert.deepEqual(opts, { retries: 3, name: '', timeout: 1000 });

  let token = 'abc';
  token &&= token.toUpperCase();
  assert.equal(token, 'ABC');
});

test('spread копирует свойства поверхностно', () => {
  const button = { width: 200, text: 'sell', style: { bold: true } };
  const redButton = { ...button, color: 'red' };
  assert.deepEqual(redButton, { width: 200, text: 'sell', style: { bold: true }, color: 'red' });
  assert.equal(redButton.style, button.style); // вложенный объект общий
});
