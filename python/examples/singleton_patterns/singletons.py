"""Варианты синглтона в Python и альтернатива через внедрение зависимостей.

Заметка: python/singleton.md. Все варианты проверены тестами в test_singletons.py.
"""

from __future__ import annotations

import functools
import threading
import time
from collections.abc import Callable
from typing import Any, ClassVar, TypeVar

T = TypeVar("T")

# Пауза внутри создания экземпляра. В тестах её увеличивают, чтобы гонка между потоками
# воспроизводилась стабильно; в реальном коде на её месте подключение к БД, чтение файла и т. п.
SLOW_INIT_SECONDS = 0.0


def _slow_init() -> None:
    if SLOW_INIT_SECONDS:
        time.sleep(SLOW_INIT_SECONDS)


# ---------------------------------------------------------------- 1. __new__


class NewSingleton:
    """Синглтон через __new__. Не потокобезопасен.

    Ловушка: __new__ возвращает старый объект, но Python всё равно вызывает __init__
    на каждый NewSingleton(...), и состояние перезаписывается.
    """

    _instance: ClassVar[NewSingleton | None] = None

    def __new__(cls, *args: Any, **kwargs: Any) -> NewSingleton:
        if cls._instance is None:
            _slow_init()  # между проверкой и присваиванием может вклиниться другой поток
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, value: int = 0) -> None:
        self.value = value


# ---------------------------------------------------------------- 2. Метакласс


class SingletonMeta(type):
    """Метакласс: перехватывает вызов класса, поэтому __init__ выполняется один раз.

    Потокобезопасен: double-checked locking. Первая проверка без блокировки — быстрый путь
    для уже созданного экземпляра, вторая под блокировкой — защита от гонки.
    Каждый класс с этим метаклассом получает свой экземпляр (словарь по классу).
    """

    _instances: ClassVar[dict[type, Any]] = {}
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls not in cls._instances:  # 1-я проверка, без блокировки
            with cls._lock:
                if cls not in cls._instances:  # 2-я проверка, под блокировкой
                    _slow_init()
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


class MetaSingleton(metaclass=SingletonMeta):
    def __init__(self, value: int = 0) -> None:
        self.value = value


class OtherMetaSingleton(metaclass=SingletonMeta):
    pass


# ---------------------------------------------------------------- 3. Декоратор


def singleton(cls: type[T]) -> Callable[..., T]:
    """Декоратор класса. Потокобезопасен (блокировка на каждый вызов, без быстрого пути).

    Ловушка: имя класса теперь указывает на функцию, поэтому isinstance(x, Cls)
    и наследование от Cls ломаются. Исходный класс доступен как .__wrapped__.
    """
    instance: list[T] = []
    lock = threading.Lock()

    @functools.wraps(cls, updated=())
    def get(*args: Any, **kwargs: Any) -> T:
        with lock:
            if not instance:
                _slow_init()
                instance.append(cls(*args, **kwargs))
        return instance[0]

    return get


@singleton
class DecoratedSingleton:
    def __init__(self, value: int = 0) -> None:
        self.value = value


# ---------------------------------------------------------------- 4. functools.cache


class HttpClient:
    created: ClassVar[int] = 0

    def __init__(self, base_url: str) -> None:
        _slow_init()
        type(self).created += 1
        self.base_url = base_url


@functools.cache
def get_client() -> HttpClient:
    """Фабрика с кешем: синглтон «лениво, по требованию», легко сбросить get_client.cache_clear().

    Ловушка: кеш потокобезопасен в том смысле, что не ломается, но функция может
    выполниться несколько раз, если потоки пришли одновременно (так написано в документации
    functools.lru_cache). Тогда разные потоки получат разные объекты.
    """
    return HttpClient("https://api.example.com")


# ---------------------------------------------------------------- 5. Borg (общее состояние)


class Borg:
    """Не один объект, а общее состояние: все экземпляры делят один __dict__.

    Объекты разные (a is not b), но атрибуты общие.
    """

    _shared_state: ClassVar[dict[str, Any]] = {}

    def __init__(self) -> None:
        self.__dict__ = self._shared_state


# ---------------------------------------------------------------- 6. Случайный синглтон


def plus_one(arr: list[int] = []) -> list[int]:  # noqa: B006 — так делать нельзя, это пример
    """Изменяемое значение по умолчанию создаётся один раз при определении функции
    и живёт между вызовами — по сути, скрытый синглтон.

    Это мой старый файл python/patterns/singleton.py, переписанный без print.
    """
    arr.append(1)
    return arr


def plus_one_fixed(arr: list[int] | None = None) -> list[int]:
    if arr is None:
        arr = []
    arr.append(1)
    return arr


# ---------------------------------------------------------------- 7. Альтернатива: DI


class UserService:
    """Зависимости передаются явно. Сколько экземпляров HttpClient — решает
    точка сборки приложения (composition root), а не сам класс.
    """

    def __init__(self, client: HttpClient, clock: Callable[[], float] = time.time) -> None:
        self.client = client
        self.clock = clock

    def profile_url(self, user_id: int) -> str:
        return f"{self.client.base_url}/users/{user_id}?ts={int(self.clock())}"


def build_app() -> dict[str, Any]:
    """Composition root: здесь, и только здесь, решается, что общее на всё приложение."""
    client = HttpClient("https://api.example.com")  # один на приложение — «синглтон по договорённости»
    return {"client": client, "users": UserService(client)}
