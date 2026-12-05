# Синглтон в Python: варианты, потоки и почему лучше DI

Синглтон гарантирует, что у класса один экземпляр на процесс. В Python это чаще всего не нужно
делать вручную: модуль уже синглтон. Разбираю пять способов, их ловушки (повторный `__init__`,
гонки потоков, сломанный `isinstance`) и почему в приложениях я предпочитаю внедрение зависимостей.
Код и тесты: [examples/singleton_patterns](examples/singleton_patterns).

## Варианты

| Способ | Ленивый | Потокобезопасен | `isinstance` | Сброс в тестах | Ловушка |
|---|---|---|---|---|---|
| экземпляр в модуле | нет, при импорте | да (блокировка импорта) | да | `monkeypatch.setattr` | `from m import x` до `reload` держит старый объект |
| `__new__` | да | нет | да | `Cls._instance = None` | `__init__` выполняется при каждом вызове |
| метакласс + double-checked locking | да | да | да | очистить `_instances` | магия, конфликт с другими метаклассами (ABC, Enum) |
| декоратор класса | да | да (с блокировкой) | **нет** | нельзя: состояние в замыкании | имя класса указывает на функцию |
| `functools.cache` на фабрике | да | частично | да | `cache_clear()` | под гонкой фабрика вызывается несколько раз |
| Borg (общий `__dict__`) | — | как у обычного объекта | да | очистить `_shared_state` | объекты разные, `a is b` ложно |

Все строки таблицы проверены тестами в
[test_singletons.py](examples/singleton_patterns/test_singletons.py) (Python 3.13.11).

## 1. Экземпляр на уровне модуля (идиоматично)

```python
# app_config.py
@dataclass
class Settings:
    debug: bool = False
    db_url: str = "sqlite:///:memory:"

settings = Settings()
```

Модуль выполняется один раз и кешируется в `sys.modules`, поэтому `from app_config import settings`
везде возвращает один объект. Импорт защищён блокировкой на уровне модуля, так что два потока
не создадут два экземпляра. Так устроены `logging.getLogger()` (реестр в модуле), `random`
(скрытый экземпляр `Random` за функциями модуля) и настройки Django (`django.conf.settings`).

> **Ловушка.** `importlib.reload(app_config)` создаёт новый `settings`, а модули, которые сделали
> `from app_config import settings` раньше, продолжают держать старый.

## 2. `__new__`

```python
class NewSingleton:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, value=0):
        self.value = value
```

> **Ловушка.** `__new__` возвращает старый объект, но Python всё равно вызывает `__init__`:
> `NewSingleton(1)` и затем `NewSingleton(2)` дают один объект с `value == 2`.

Между проверкой `is None` и присваиванием может переключиться поток. Тест
`test_new_singleton_race` запускает 8 потоков через `threading.Barrier` и с искусственной паузой
внутри создания получает несколько разных объектов.

## 3. Метакласс и double-checked locking

```python
class SingletonMeta(type):
    _instances = {}
    _lock = threading.Lock()

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:          # быстрый путь без блокировки
            with cls._lock:
                if cls not in cls._instances:  # повторная проверка под блокировкой
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]
```

Метакласс перехватывает сам вызов класса, поэтому `__init__` выполняется один раз. Первая проверка
нужна для скорости (после создания блокировка не берётся), вторая — для корректности: пока поток ждал
блокировку, другой мог успеть создать экземпляр.

В C++ и Java double-checked locking без барьеров памяти сломан: другой поток может увидеть ссылку
на ещё не до конца сконструированный объект. В CPython с GIL присваивание в `dict` атомарно, и
проблемы нет. В free-threaded сборке (3.13t, PEP 703) `dict` защищён внутренними блокировками,
и паттерн, по-видимому, тоже корректен ⚠️ не проверено.

## 4. Декоратор

```python
def singleton(cls):
    instance, lock = [], threading.Lock()

    @functools.wraps(cls, updated=())
    def get(*args, **kwargs):
        with lock:
            if not instance:
                instance.append(cls(*args, **kwargs))
        return instance[0]
    return get
```

Коротко и потокобезопасно, но после декорирования `DecoratedSingleton` — функция:
`isinstance(x, DecoratedSingleton)` бросает `TypeError`, от класса нельзя наследоваться,
а экземпляр в замыкании нельзя сбросить между тестами.

## 5. `functools.cache` на фабрике

```python
@functools.cache
def get_client() -> HttpClient:
    return HttpClient("https://api.example.com")
```

Ленивое создание, сброс одной строкой (`get_client.cache_clear()`), класс остаётся обычным классом.
Этот же приём FastAPI рекомендует для настроек (`@lru_cache def get_settings()`).

> **Ловушка.** Документация `functools.lru_cache`: кеш потокобезопасен (структура данных не ломается),
> но функция может выполниться больше одного раза, если другой поток вызвал её до того, как первый
> вызов закончился. Тест `test_cache_factory_is_not_once_under_threads` это воспроизводит: 8 потоков
> создают несколько клиентов. Если создание дорогое или должно быть строго однократным, нужна блокировка.

## Borg и случайный синглтон

**Borg** (Alex Martelli): все экземпляры делят один `__dict__`. Объекты разные, состояние общее.
Встречается редко: обычно важна не идентичность объекта, а общее состояние, и тогда хватает модуля.

**Изменяемый аргумент по умолчанию** — синглтон, который никто не заказывал:

```python
def plus_one(arr=[]):
    arr.append(1)
    return arr

plus_one()  # [1]
plus_one()  # [1, 1] — тот же список
```

Значение по умолчанию вычисляется один раз при определении функции и хранится в
`plus_one.__defaults__`. Исправление — `arr=None` и `if arr is None: arr = []`.
С этого примера когда-то начинался мой файл про синглтон.

## Почему синглтон часто антипаттерн

| Проблема | Как проявляется |
|---|---|
| скрытая зависимость | по сигнатуре `UserService()` не видно, что он ходит в сеть через глобальный клиент |
| общее состояние между тестами | тест A меняет синглтон, тест B падает только при запуске после A; нужна фикстура сброса (она есть в моих тестах, и это симптом) |
| нельзя подменить | для мока приходится патчить модуль (`mock.patch("app.client")`), причём по месту использования, а не определения |
| один на процесс навсегда | два приложения с разной конфигурацией в одном процессе (тесты, мультитенантность) не поднять |
| потоки и процессы | гонки при ленивом создании; после `fork` каждый процесс получает свою копию, и «один на всё» уже неправда |

## Альтернатива: внедрение зависимостей

```python
class UserService:
    def __init__(self, client: HttpClient, clock: Callable[[], float] = time.time):
        self.client = client
        self.clock = clock

def build_app():  # composition root
    client = HttpClient("https://api.example.com")  # один на приложение — по договорённости
    return {"client": client, "users": UserService(client)}
```

«Один экземпляр» становится решением точки сборки приложения, а не свойством класса. В тестах
передаю фейк: `UserService(FakeClient(), clock=lambda: 1_700_000_000)`, без патчей и фикстур сброса.
В FastAPI ту же роль играет `Depends` + `app.dependency_overrides`
(см. [DI в FastAPI и Django](../web/backend/01-dependency-injection.md)).

Когда синглтон всё же уместен: логгер, реестр плагинов, кеш, пул соединений — объекты без
бизнес-состояния, которые и так живут весь процесс. Даже тогда я делаю его экземпляром в модуле
или фабрикой с `functools.cache`, а не метаклассом.

## Источники

- [functools.lru_cache](https://docs.python.org/3/library/functools.html#functools.lru_cache): оговорка про многократный вызов в потоках
- [Python Patterns Guide: The Global Object Pattern](https://python-patterns.guide/python/module-globals/) и [The Singleton Pattern](https://python-patterns.guide/gang-of-four/singleton/), Brandon Rhodes
- [Data model: `__new__`](https://docs.python.org/3/reference/datamodel.html#object.__new__): когда вызывается `__init__`
- [Double-checked locking](https://en.wikipedia.org/wiki/Double-checked_locking)
- [PEP 703 — Making the GIL Optional](https://peps.python.org/pep-0703/)
- [FastAPI: Settings and Environment Variables](https://fastapi.tiangolo.com/advanced/settings/): `@lru_cache` для настроек
