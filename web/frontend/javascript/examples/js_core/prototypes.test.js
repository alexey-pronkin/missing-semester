// Прототипное наследование: поиск свойства идёт по цепочке [[Prototype]] до null.
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('поиск свойства по цепочке и затенение', () => {
  const animal = { eats: true, describe() { return `${this.name} eats: ${this.eats}`; } };
  const rabbit = Object.create(animal);
  rabbit.name = 'Rabbit';
  assert.equal(rabbit.eats, true); // найдено в прототипе
  assert.equal(Object.hasOwn(rabbit, 'eats'), false);
  assert.equal(rabbit.describe(), 'Rabbit eats: true'); // this — объект вызова, а не прототип
  rabbit.eats = false; // запись создаёт собственное свойство
  assert.equal(animal.eats, true);
  assert.equal(Object.getPrototypeOf(rabbit), animal);
});

test('функция-конструктор и prototype', () => {
  function User(name) {
    this.name = name;
  }
  User.prototype.hi = function () {
    return `hi, ${this.name}`;
  };
  const u = new User('Ann');
  assert.equal(Object.getPrototypeOf(u), User.prototype);
  assert.equal(u.hi(), 'hi, Ann');
  assert.equal(u.constructor, User);
  assert.equal(Object.hasOwn(u, 'hi'), false); // метод общий для всех экземпляров
});

test('class — синтаксис над той же моделью', () => {
  class Animal {
    constructor(name) { this.name = name; }
    speak() { return `${this.name} makes a sound`; }
  }
  class Dog extends Animal {
    speak() { return `${super.speak()} (woof)`; }
  }
  const d = new Dog('Rex');
  assert.equal(d.speak(), 'Rex makes a sound (woof)');
  assert.equal(typeof Dog, 'function');
  assert.equal(Object.getPrototypeOf(Dog.prototype), Animal.prototype);
  assert.equal(Object.getPrototypeOf(Dog), Animal); // статика тоже наследуется
  assert.ok(d instanceof Animal);
});

test('полная цепочка заканчивается null', () => {
  const chain = [];
  let p = Object.getPrototypeOf([]);
  while (p) {
    chain.push(p);
    p = Object.getPrototypeOf(p);
  }
  assert.deepEqual(chain, [Array.prototype, Object.prototype]);
  assert.equal(Object.getPrototypeOf(Object.create(null)), null);
  assert.equal('toString' in Object.create(null), false); // «голый» словарь без унаследованных ключей
});

test('instanceof проверяет наличие prototype в цепочке', () => {
  function A() {}
  const a = new A();
  assert.ok(a instanceof A);
  A.prototype = {}; // подменили prototype — старые объекты больше не instanceof
  assert.equal(a instanceof A, false);
});
