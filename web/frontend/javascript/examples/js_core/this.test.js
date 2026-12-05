// Правила привязки this, по убыванию приоритета: new > bind/call/apply > вызов через объект > по умолчанию.
// Файл — ES-модуль, а модули всегда в strict mode.
import { test } from 'node:test';
import assert from 'node:assert/strict';

function whoAmI() {
  return this;
}

test('по умолчанию: в strict mode this === undefined', () => {
  assert.equal(whoAmI(), undefined);
});

test('по умолчанию: в sloppy mode this === globalThis', () => {
  const sloppy = new Function('return this'); // Function создаёт код вне strict mode
  assert.equal(sloppy(), globalThis);
});

test('неявная привязка: объект слева от точки', () => {
  const obj = { whoAmI };
  assert.equal(obj.whoAmI(), obj);
});

test('потеря this при передаче метода как значения', () => {
  const obj = { name: 'obj', getName() { return this?.name; } };
  const detached = obj.getName;
  assert.equal(detached(), undefined);
  assert.equal([1].map(obj.getName)[0], undefined);
});

test('call и apply задают this и отличаются только передачей аргументов', () => {
  function greet(greeting, mark) {
    return `${greeting}, ${this.name}${mark}`;
  }
  const user = { name: 'Ann' };
  assert.equal(greet.call(user, 'Hi', '!'), 'Hi, Ann!');
  assert.equal(greet.apply(user, ['Hi', '!']), 'Hi, Ann!');
});

test('bind возвращает новую функцию; повторный bind this не меняет', () => {
  const a = { id: 'a' };
  const b = { id: 'b' };
  const boundA = whoAmI.bind(a);
  assert.equal(boundA(), a);
  assert.equal(boundA.call(b), a);
  assert.equal(boundA.bind(b)(), a);
});

test('bind фиксирует и аргументы (частичное применение)', () => {
  const add = (x, y) => x + y;
  const inc = add.bind(null, 1);
  assert.equal(inc(41), 42);
});

test('new сильнее bind', () => {
  function Point(x) {
    this.x = x;
  }
  const Bound = Point.bind({ ignored: true });
  const p = new Bound(1);
  assert.ok(p instanceof Point);
  assert.equal(p.x, 1);
});

test('стрелочная функция берёт this из внешней области и игнорирует call/bind', () => {
  const obj = {
    name: 'obj',
    regular() {
      const arrow = () => this;
      return arrow;
    },
  };
  const arrow = obj.regular();
  assert.equal(arrow(), obj);
  assert.equal(arrow.call({ other: true }), obj);
  assert.equal(arrow.bind({ other: true })(), obj);
});

test('стрелка как метод объекта не видит сам объект', () => {
  const obj = { name: 'obj', getName: () => this };
  assert.equal(obj.getName(), undefined); // this модуля верхнего уровня
});

test('стрелку нельзя вызвать через new, и у неё нет arguments и prototype', () => {
  const Arrow = () => {};
  assert.throws(() => new Arrow(), TypeError);
  assert.equal(Arrow.prototype, undefined);
  function regular() {
    const inner = () => arguments.length; // arguments внешней функции
    return inner();
  }
  assert.equal(regular(1, 2, 3), 3);
});

test('this в методе класса при передаче как колбэк теряется', () => {
  class Counter {
    count = 0;
    inc() { this.count++; }
    incArrow = () => { this.count++; }; // поле-стрелка: this привязан к экземпляру
  }
  const c = new Counter();
  const { inc, incArrow } = c;
  assert.throws(() => inc(), TypeError); // тело класса всегда strict: this === undefined
  incArrow();
  assert.equal(c.count, 1);
});
