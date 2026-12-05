# Вопросы по JavaScript

Короткие ответы на частые вопросы по JS и браузеру: от загрузки страницы до event loop и прототипов.
Поведение из ответов проверено тестами в [examples/js_core](examples/js_core) (Node 25).

## Как работает браузер

Что происходит между вводом URL и картинкой на экране:

1. **Сеть.** DNS → TCP + TLS (или QUIC для HTTP/3) → HTTP-запрос → ответ с HTML.
2. **Парсинг.** HTML превращается в DOM, CSS — в CSSOM. Обычный `<script>` останавливает парсер, пока не скачается и не выполнится.
3. **Render tree.** DOM + CSSOM без невидимых узлов (`display: none`, `<head>`).
4. **Layout (reflow).** Расчёт размеров и позиций.
5. **Paint.** Отрисовка пикселей по слоям.
6. **Composite.** Склейка слоёв на GPU.

| Атрибут `<script>` | Скачивание | Выполнение | Порядок |
|---|---|---|---|
| без атрибутов | блокирует парсер | сразу | по порядку |
| `async` | параллельно | как только скачался | не гарантирован |
| `defer` | параллельно | после парсинга, до `DOMContentLoaded` | по порядку |
| `type="module"` | параллельно | как `defer` | по порядку |

Изменение `width`, `top`, `font-size` запускает layout → paint → composite. `transform` и `opacity` обычно обходятся только композицией, поэтому анимируют их.

> **Ловушка.** Чтение `offsetHeight` или `getBoundingClientRect()` сразу после записи стилей заставляет браузер синхронно пересчитать layout. Чередование чтений и записей в цикле — layout thrashing.

## Куки

Сервер ставит куку заголовком `Set-Cookie`, браузер сам отправляет её в `Cookie` на подходящие запросы.

```http
Set-Cookie: __Host-session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=3600
```

| Атрибут | Что делает |
|---|---|
| `HttpOnly` | кука недоступна из JS (`document.cookie`), XSS не может её украсть |
| `Secure` | отправляется только по HTTPS |
| `SameSite=Strict` | не отправляется ни с одним межсайтовым запросом, даже при переходе по ссылке |
| `SameSite=Lax` | межсайтово отправляется только при навигации верхнего уровня безопасным методом (переход по ссылке, GET-форма); Chrome считает `Lax` значением по умолчанию |
| `SameSite=None` | отправляется всегда, требует `Secure` |
| `Domain` | без него кука только для точного хоста; с ним — и для поддоменов |
| `Path` | префикс пути, для которого кука отправляется |
| `Expires` / `Max-Age` | без них кука сессионная и живёт до закрытия браузера |
| префикс `__Host-` | браузер требует `Secure`, `Path=/` и отсутствие `Domain` |

`SameSite` смотрит на **сайт** (схема + регистрируемый домен: `https://example.com`), а не на origin: `api.example.com` и `app.example.com` — один сайт, но разные origin.

> **Ловушка.** `SameSite=Lax` — защита от CSRF только для небезопасных методов. Если сервер меняет состояние на GET, кука уйдёт с межсайтовой ссылкой.

## CORS

**Same-origin policy (SOP):** скрипт со страницы `https://app.example.com` не может читать ответы с другого origin. Origin — это схема + хост + порт.
**CORS** — способ, которым сервер ослабляет SOP: заголовками говорит браузеру, каким origin можно читать его ответы.

### Простой запрос

Метод `GET`, `HEAD` или `POST`, только «безопасные» заголовки (`Accept`, `Accept-Language`, `Content-Language`, `Content-Type`), а `Content-Type` — только `text/plain`, `multipart/form-data` или `application/x-www-form-urlencoded`. Такие запросы браузер умел слать и до CORS (формы, `<img>`), поэтому шлёт их сразу:

```http
GET /api/items HTTP/1.1
Origin: https://app.example.com

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

Если `Access-Control-Allow-Origin` не совпал, браузер не отдаст ответ JS. Но **запрос уже дошёл до сервера и выполнился**.

### Preflight

Всё остальное (`PUT`, `DELETE`, `Content-Type: application/json`, `Authorization`, свои заголовки) браузер сначала согласовывает запросом `OPTIONS`:

```http
OPTIONS /api/items/1 HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: DELETE
Access-Control-Request-Headers: authorization, content-type

HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, DELETE
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
```

Только после успешного preflight уходит настоящий `DELETE`. `Max-Age` кеширует разрешение, чтобы не делать `OPTIONS` перед каждым запросом.

### Credentials

По умолчанию `fetch` на чужой origin не отправляет куки. Чтобы отправить:

```javascript
fetch('https://api.example.com/me', { credentials: 'include' });
```

Сервер должен ответить `Access-Control-Allow-Credentials: true` и **конкретным** origin в `Access-Control-Allow-Origin`: с `*` браузер ответ не отдаст. `*` в `Allow-Headers` и `Allow-Methods` при credentials тоже не работает.

### Почему это защита только в браузере

- CORS проверяет браузер, а не сервер. `curl`, Postman и бэкенд-сервисы заголовки CORS игнорируют.
- CORS защищает **пользователя**: чужой сайт не может от его имени (с его куками) прочитать ответы вашего API.
- CORS не защищает **сервер**: простой запрос выполняется до проверки. От CSRF спасают `SameSite`, CSRF-токены и проверка `Origin`, а не CORS.

> **Ловушка.** Отражать любой `Origin` в `Access-Control-Allow-Origin` вместе с `Allow-Credentials: true` — то же самое, что выключить SOP для залогиненных пользователей.

## Аутентификация и авторизация

| | Аутентификация (authN) | Авторизация (authZ) |
|---|---|---|
| Вопрос | кто ты? | что тебе можно? |
| Чем | пароль, OTP, passkey, OAuth/OIDC, сертификат | роли (RBAC), атрибуты (ABAC), владение объектом |
| Результат | личность: сессия, ID-токен | решение «можно / нельзя» на конкретное действие |
| HTTP-ошибка | `401 Unauthorized` (не знаем, кто вы) | `403 Forbidden` (знаем, но нельзя) |
| Порядок | сначала | потом, на каждом запросе |

Подробнее: [авторизация](../../../architecture/auth/README.md), [паттерны авторизации в браузере](../../../architecture/auth/browser-auth-patterns.md).

## Типы

Семь примитивов (`number`, `bigint`, `string`, `boolean`, `undefined`, `null`, `symbol`) и `object`. Функции и массивы — объекты.

- Примитивы неизменяемы и копируются по значению.
- Объекты передаются по ссылке: две переменные могут указывать на один объект.

```javascript
typeof null;        // 'object' — историческая ошибка
typeof [];          // 'object', массив проверяют Array.isArray
typeof (() => {});  // 'function'
typeof NaN;         // 'number'
```

## null и undefined

| | `undefined` | `null` |
|---|---|---|
| Смысл | значения нет, потому что его не задали | значения нет, и это задано явно |
| Откуда | неинициализированная переменная, нет свойства, функция без `return`, пропущенный аргумент | только если кто-то присвоил |
| `typeof` | `'undefined'` | `'object'` |
| `Number(x)` | `NaN` | `0` |
| `JSON.stringify` | ключ выбрасывается | `null` |
| Параметр по умолчанию | срабатывает | не срабатывает |

`null == undefined` истинно, а `null === undefined` ложно. Проверка «нет значения» одной строкой: `x == null` или `x ?? fallback`.

## == и ===

`===` сравнивает без приведения типов. `==` сначала приводит типы по алгоритму IsLooselyEqual:

- `null == undefined` — `true`, а с остальными значениями `null` и `undefined` не равны;
- число и строка → строка приводится к числу;
- boolean → число (`true` → 1);
- объект и примитив → объект приводится к примитиву (`valueOf` / `toString`);
- `NaN` не равен ничему, даже себе.

```javascript
0 == '';            // true
'' == '0';          // false: обе строки
true == 'true';     // false: 1 == NaN
[] == false;        // true:  '' == 0 → 0 == 0
null == 0;          // false
NaN === NaN;        // false, Object.is(NaN, NaN) — true
```

Полная таблица проверена в [coercion.test.js](examples/js_core/coercion.test.js). Правило: всегда `===`, кроме `x == null`.

## Приведение типов

![Таблица приведения типов](type-conversion.webp)

Таблица из книги Flanagan, «JavaScript: The Definitive Guide».

- `+` с хотя бы одной строкой — конкатенация, остальные арифметические операторы приводят к числу: `1 + '2'` → `'12'`, `'3' - 1` → `2`.
- Объект в примитив: `Symbol.toPrimitive`, иначе `valueOf`, затем `toString` (для подсказки `string` — наоборот).
- Ложных значений ровно восемь: `false`, `0`, `-0`, `0n`, `''`, `null`, `undefined`, `NaN`. Всё остальное истинно, включая `'0'`, `[]` и `{}`.

```javascript
+'';          // 0
+'42px';      // NaN, а parseInt('42px', 10) — 42
[] + {};      // '[object Object]'
null + 1;     // 1
undefined + 1; // NaN
```

## Логические операторы

`&&`, `||`, `??` возвращают один из операндов, а не обязательно `true`/`false`, и вычисляют правую часть только при необходимости (short-circuit).

| Выражение | Возвращает |
|---|---|
| `a && b` | `a`, если `a` ложно, иначе `b` |
| `a \|\| b` | `a`, если `a` истинно, иначе `b` |
| `a ?? b` | `a`, если `a` не `null`/`undefined`, иначе `b` |
| `a?.b` | `undefined`, если `a` равно `null`/`undefined`, иначе `a.b`; остаток цепочки не вычисляется |

```javascript
const retries = 0;
retries || 3;      // 3 — ноль потерян
retries ?? 3;      // 0
user.profile?.address.city;  // undefined, даже если profile === null
isReady && start();          // вызов без if
opts.timeout ??= 1000;       // присвоить, только если null/undefined
```

Подробнее с тестами: [logical.test.js](examples/js_core/logical.test.js).

## Замыкание (closure)

Функция запоминает лексическое окружение, в котором её создали, и видит его переменные после того, как внешняя функция завершилась. Замыкание хранит ссылку на переменную, а не копию значения.

```javascript
function makeCounter() {
  let count = 0;            // приватное состояние
  return { inc: () => ++count, get: () => count };
}
const c = makeCounter();
c.inc(); c.inc();
c.get();                     // 2
```

Применение: приватные данные, фабрики, мемоизация, каррирование, обработчики событий.

> **Ловушка.** `for (var i ...)` создаёт одну переменную на весь цикл, и все колбэки увидят последнее значение `i`. `let` создаёт новую привязку на каждую итерацию.

## Область видимости

| | `var` | `let` / `const` | function declaration |
|---|---|---|---|
| Область | функция | блок `{}` | функция (в strict mode — блок) |
| Всплытие | да, со значением `undefined` | да, но в TDZ | да, целиком |
| Повторное объявление | можно | `SyntaxError` | можно |
| Свойство `window` на верхнем уровне скрипта | да | нет | да |

Область видимости лексическая: определяется местом в коде, а не местом вызова. Поиск переменной идёт от текущей области наружу до глобальной.

## Всплытие (hoisting)

До выполнения кода движок регистрирует все объявления области.

```javascript
console.log(v);       // undefined
var v = 1;

declared();           // работает: function declaration всплывает целиком
function declared() {}

expr();               // TypeError: expr is not a function
var expr = function () {};

console.log(l);       // ReferenceError: Cannot access 'l' before initialization
let l = 1;
```

`let`, `const` и `class` тоже всплывают, но до строки объявления находятся во **временной мёртвой зоне** (TDZ): любое обращение, даже `typeof`, бросает `ReferenceError`. Поэтому внутренняя `const name` в блоке затеняет внешнюю `name` уже с первой строки блока.

## Стрелочная функция и обычная

| | Обычная | Стрелочная |
|---|---|---|
| `this` | зависит от способа вызова | берётся из внешней области, `call`/`bind` его не меняют |
| `arguments` | свой | нет, видит `arguments` внешней функции |
| `new` | можно, кроме методов в сокращённой записи `{ m() {} }` | `TypeError` |
| `prototype` | есть | нет |
| `super`, `new.target` | свои | из внешней области |
| Как метод объекта | `this` — объект | `this` — внешний, не объект |

Стрелки удобны для колбэков внутри методов, где нужен `this` метода. Методы объектов и классов пишут обычными функциями.

## call, apply и bind

Все три задают `this` явно.

| | Вызывает сразу | Аргументы |
|---|---|---|
| `fn.call(ctx, a, b)` | да | списком |
| `fn.apply(ctx, [a, b])` | да | массивом |
| `fn.bind(ctx, a)` | нет, возвращает новую функцию | частично фиксирует |

```javascript
function greet(greeting) { return `${greeting}, ${this.name}`; }
const user = { name: 'Ann' };
greet.call(user, 'Hi');      // 'Hi, Ann'
greet.apply(user, ['Hi']);   // 'Hi, Ann'
const hi = greet.bind(user, 'Hi');
hi();                        // 'Hi, Ann'
hi.call({ name: 'Bob' });    // 'Hi, Ann': bind сильнее call
```

Сейчас `apply` для передачи массива почти не нужен: `fn(...args)`.

## this

`this` определяется в момент вызова. Правила по убыванию приоритета:

| Правило | Как вызвана | `this` |
|---|---|---|
| `new` | `new Fn()` | новый объект |
| Явная привязка | `fn.call(ctx)`, `fn.apply(ctx)`, `fn.bind(ctx)()` | `ctx` |
| Неявная привязка | `obj.fn()` | `obj` |
| По умолчанию | `fn()` | `undefined` в strict mode (модули, классы), `globalThis` в sloppy mode |
| Стрелочная функция | любой | `this` внешней области, правила выше не действуют |

```javascript
const obj = { name: 'obj', getName() { return this?.name; } };
obj.getName();                 // 'obj'
const detached = obj.getName;
detached();                    // undefined: метод оторван от объекта
setTimeout(obj.getName);       // тоже не obj: таймер вызывает функцию без объекта
setTimeout(() => obj.getName()); // 'obj'
```

> **Ловушка.** Метод класса, переданный как колбэк (`button.onclick = this.handle`), теряет `this`. Чинят через `this.handle.bind(this)` или поле-стрелку `handle = () => {...}`.

## Event loop

JS выполняется в одном потоке. Пока стек вызовов не пуст, ничего другого не происходит. Когда стек опустел:

1. Выполнить **все** микрозадачи, включая добавленные по ходу.
2. В браузере при необходимости отрисовать кадр (`requestAnimationFrame` → layout → paint).
3. Взять **одну** макрозадачу и вернуться к шагу 1.

| Микрозадачи | Макрозадачи |
|---|---|
| `.then/.catch/.finally`, продолжение после `await` | `setTimeout`, `setInterval` |
| `queueMicrotask` | события DOM, сетевые и I/O колбэки |
| `MutationObserver` | `MessageChannel`, `setImmediate` (Node) |
| `process.nextTick` (Node, своя очередь перед промисами) | |

```javascript
console.log('sync 1');
setTimeout(() => console.log('timeout'), 0);
Promise.resolve()
  .then(() => console.log('then 1'))
  .then(() => console.log('then 2'));
queueMicrotask(() => console.log('microtask'));
console.log('sync 2');

// sync 1, sync 2, then 1, microtask, then 2, timeout
```

`then 2` идёт после `microtask`: он попадает в очередь только когда выполнился `then 1`.

Ещё два факта, проверенные в [event-loop.test.js](examples/js_core/event-loop.test.js):

- `async`-функция выполняется синхронно до первого `await`, остаток — микрозадача. Executor в `new Promise(executor)` тоже синхронный.
- Микрозадача, поставленная из первого `setTimeout`, выполнится раньше второго `setTimeout`.

> **Ловушка.** Бесконечная цепочка микрозадач блокирует отрисовку и таймеры так же, как `while (true)`. Тяжёлую работу дробят через `setTimeout`/`scheduler.yield()` или выносят в Web Worker.

> **Ловушка (Node).** Порядок `process.nextTick` и промисов зависит от типа модуля: в CommonJS сначала `nextTick`, в ES-модуле сначала промис, потому что верхний уровень модуля сам выполняется внутри микрозадачи. Проверено на Node 25.

## Promise

Промис — объект для результата асинхронной операции. Состояния: `pending` → `fulfilled` или `rejected`, меняется один раз. `then` всегда возвращает новый промис, `throw` внутри `then` превращается в reject, `catch` его ловит.

```javascript
const res = await Promise.resolve(1)
  .then((x) => x + 1)
  .then(() => { throw new Error('boom'); })
  .catch((e) => `caught ${e.message}`);  // 'caught boom'
```

| Комбинатор | Выполняется, когда | Отклоняется, когда | Результат |
|---|---|---|---|
| `Promise.all` | все выполнены | первый отказ | массив значений в порядке аргументов |
| `Promise.allSettled` | все завершены | никогда | `[{status, value \| reason}]` |
| `Promise.race` | первый завершившийся выполнен | первый завершившийся отклонён | значение или ошибка первого |
| `Promise.any` | первый выполненный | все отклонены | значение или `AggregateError` |

```javascript
const timeout = (ms) => new Promise((_, reject) =>
  setTimeout(() => reject(new Error('timeout')), ms));
await Promise.race([fetch(url), timeout(5000)]);
```

> **Ловушка.** `Promise.all` при отказе не отменяет остальные операции, они продолжают работать. Для настоящей отмены нужен `AbortController`. `await` в цикле `for` запускает операции последовательно, `Promise.all(items.map(fn))` — параллельно.

## Прототипы и наследование

У каждого объекта есть скрытая ссылка `[[Prototype]]`. Если свойства нет в самом объекте, поиск идёт по цепочке прототипов до `null`. Запись свойства всегда создаёт собственное свойство и затеняет унаследованное.

```javascript
const animal = { eats: true };
const rabbit = Object.create(animal);
rabbit.eats;                       // true, из прототипа
Object.hasOwn(rabbit, 'eats');     // false

function User(name) { this.name = name; }
User.prototype.hi = function () { return `hi, ${this.name}`; };
new User('Ann').hi();              // методы общие, лежат в User.prototype
```

`class` — синтаксис над той же моделью:

```javascript
class Dog extends Animal {}
Object.getPrototypeOf(Dog.prototype) === Animal.prototype; // true: наследуются методы
Object.getPrototypeOf(Dog) === Animal;                     // true: и статика
```

- `obj.__proto__` устарел, вместо него `Object.getPrototypeOf` / `Object.setPrototypeOf`.
- `fn.prototype` — не прототип самой функции, а объект, который станет прототипом созданных через `new fn()` экземпляров.
- `a instanceof A` проверяет, есть ли `A.prototype` в цепочке `a`.
- `Object.create(null)` — словарь без унаследованных ключей вроде `toString`.

## Каррирование

Каррирование превращает `f(a, b, c)` в `f(a)(b)(c)`. Частичное применение фиксирует часть аргументов: `f.bind(null, a)`.

```javascript
function curry(fn) {
  return function curried(...args) {
    if (args.length >= fn.length) return fn.apply(this, args);
    return (...more) => curried.apply(this, [...args, ...more]);
  };
}

const log = curry((level, scope, msg) => `[${level}] ${scope}: ${msg}`);
const dbError = log('ERROR')('db');
dbError('timeout');   // '[ERROR] db: timeout'
log('INFO', 'api', 'ok');
```

Зачем: переиспользуемые специализированные функции, композиция в point-free стиле.

> **Ловушка.** `fn.length` не учитывает rest-параметры и параметры со значением по умолчанию, поэтому такой `curry` вызовет `(...xs) => ...` сразу.

## CSS и HTML

**Каскад** решает, какое из конфликтующих объявлений победит. Критерии по порядку, следующий учитывается только при равенстве предыдущих:

1. Происхождение и важность: `!important` пользовательского агента > `!important` пользователя > `!important` автора > обычные стили автора > пользователя > агента. Анимации и переходы встраиваются в этот порядок отдельно.
2. Контекст: при конфликте стилей Shadow DOM и внешней страницы.
3. Стиль в атрибуте `style`.
4. Слои `@layer`: стили вне слоёв побеждают стили в слоях, из слоёв побеждает объявленный позже.
5. Специфичность селектора: `(id, классы/атрибуты/псевдоклассы, теги)`.
6. Порядок в коде: побеждает последнее объявление.

**Подвинуть блок:** `transform: translate(...)` не влияет на соседей и не запускает layout. `position: relative; top/left` тоже не двигает соседей, но пересчитывает layout. `margin` сдвигает и соседей.

**Невалидный HTML** браузер не отвергает, а исправляет по алгоритму парсинга. Например, `<table><tr>` без `<tbody>` в DOM получит `<tbody>`, поэтому селектор `table > tr` не сработает.

## Источники

- [MDN: Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN: Equality comparisons and sameness](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Equality_comparisons_and_sameness)
- [MDN: Using microtasks](https://developer.mozilla.org/en-US/docs/Web/API/HTML_DOM_API/Microtask_guide)
- [MDN: Inheritance and the prototype chain](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Inheritance_and_the_prototype_chain)
- [MDN: Cascade](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_cascade/Cascade)
- [Jake Archibald: Tasks, microtasks, queues and schedules](https://jakearchibald.com/2015/tasks-microtasks-queues-and-schedules/)
- [javascript.info](https://javascript.info/)
- David Flanagan, «JavaScript: The Definitive Guide», 7th ed., таблица 3-2
