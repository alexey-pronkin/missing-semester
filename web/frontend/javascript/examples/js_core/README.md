# js_core

Тесты на поведение JS из [заметки с вопросами](../../questions.md). Каждый файл — одна тема.

| Файл | Что проверяет |
|---|---|
| `event-loop.test.js` | синхронный код → микрозадачи → таймер, микрозадачи между таймерами, `async` до первого `await` |
| `closures.test.js` | приватное состояние, `var` и `let` в цикле, мемоизация |
| `hoisting.test.js` | всплытие `var` и функций, TDZ для `let`/`const`/`class`, `typeof` в TDZ |
| `this.test.js` | default/implicit/explicit/`new`-привязка, стрелки, потеря `this` |
| `coercion.test.js` | `typeof`, `null` и `undefined`, таблица `==`, приведение в арифметике, falsy-значения |
| `logical.test.js` | `&&`, `\|\|`, `??`, `?.`, short-circuit, `\|\|=`/`&&=`/`??=`, spread |
| `currying.test.js` | `curry` через `fn.length`, частичное применение |
| `prototypes.test.js` | цепочка прототипов, конструкторы, `class extends`, `instanceof` |
| `promises.test.js` | `all`, `allSettled`, `race`, `any`, цепочки `then`/`catch`, последовательно и параллельно |

Файлы — ES-модули без зависимостей, поэтому код в них выполняется в strict mode.

```bash
node --test
```

Проверено на Node 25.
