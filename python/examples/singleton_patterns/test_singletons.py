import importlib
import sys
import threading

import pytest

import singletons
from singletons import (
    Borg,
    DecoratedSingleton,
    HttpClient,
    MetaSingleton,
    NewSingleton,
    OtherMetaSingleton,
    SingletonMeta,
    UserService,
    build_app,
    get_client,
    plus_one,
    plus_one_fixed,
)


@pytest.fixture(autouse=True)
def reset_singletons(monkeypatch):
    """Синглтоны переживают тесты, поэтому каждый тест начинаем с чистого состояния.
    Сама необходимость такой фикстуры — главный аргумент против синглтонов."""
    NewSingleton._instance = None
    SingletonMeta._instances.clear()
    # у DecoratedSingleton экземпляр спрятан в замыкании декоратора: снаружи его не сбросить
    get_client.cache_clear()
    HttpClient.created = 0
    Borg._shared_state.clear()
    yield


def run_in_threads(fn, n=8):
    """Запускает fn одновременно в n потоках (через Barrier) и возвращает результаты."""
    barrier = threading.Barrier(n)
    results = [None] * n

    def worker(i):
        barrier.wait()
        results[i] = fn()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


# ---------------------------------------------------------------- модуль


def test_module_instance_is_shared():
    import app_config
    from app_config import settings

    settings.features.add("beta")
    assert importlib.import_module("app_config").settings is settings
    assert sys.modules["app_config"] is app_config
    assert "beta" in app_config.settings.features


def test_module_reload_creates_new_instance():
    import app_config

    old = app_config.settings
    importlib.reload(app_config)
    try:
        # ловушка: тот, кто сделал `from app_config import settings` до reload, держит старый объект
        assert app_config.settings is not old
    finally:
        app_config.settings = old


# ---------------------------------------------------------------- __new__


def test_new_singleton_reruns_init():
    a = NewSingleton(1)
    b = NewSingleton(2)
    assert a is b
    assert a.value == 2  # __init__ вызвался повторно и перезаписал состояние


def test_new_singleton_race(monkeypatch):
    monkeypatch.setattr(singletons, "SLOW_INIT_SECONDS", 0.05)
    instances = run_in_threads(NewSingleton)
    assert len({id(x) for x in instances}) > 1  # без блокировки потоки создали несколько объектов


# ---------------------------------------------------------------- метакласс


def test_metaclass_singleton_runs_init_once():
    a = MetaSingleton(1)
    b = MetaSingleton(2)
    assert a is b
    assert a.value == 1
    assert isinstance(a, MetaSingleton)
    assert OtherMetaSingleton() is not a  # у каждого класса свой экземпляр


def test_metaclass_singleton_thread_safe(monkeypatch):
    monkeypatch.setattr(singletons, "SLOW_INIT_SECONDS", 0.05)
    instances = run_in_threads(MetaSingleton)
    assert len({id(x) for x in instances}) == 1


# ---------------------------------------------------------------- декоратор


def test_decorator_singleton():
    a = DecoratedSingleton(1)
    assert DecoratedSingleton(2) is a
    assert a.value == 1
    # ловушка: DecoratedSingleton теперь функция
    assert not isinstance(DecoratedSingleton, type)
    with pytest.raises(TypeError):
        isinstance(a, DecoratedSingleton)
    assert isinstance(a, DecoratedSingleton.__wrapped__)


def test_decorator_singleton_thread_safe(monkeypatch):
    monkeypatch.setattr(singletons, "SLOW_INIT_SECONDS", 0.05)

    @singletons.singleton
    class Fresh:
        pass

    assert len({id(x) for x in run_in_threads(Fresh)}) == 1


# ---------------------------------------------------------------- functools.cache


def test_cache_factory():
    assert get_client() is get_client()
    assert HttpClient.created == 1
    get_client.cache_clear()  # в тестах сбрасывается одной строкой
    get_client()
    assert HttpClient.created == 2


def test_cache_factory_is_not_once_under_threads(monkeypatch):
    monkeypatch.setattr(singletons, "SLOW_INIT_SECONDS", 0.05)
    clients = run_in_threads(get_client)
    assert HttpClient.created > 1  # фабрика выполнилась несколько раз
    assert len({id(c) for c in clients}) > 1
    assert get_client() is get_client()  # но потом в кеше остаётся один


# ---------------------------------------------------------------- Borg


def test_borg_shares_state_not_identity():
    a, b = Borg(), Borg()
    a.x = 42
    assert a is not b
    assert b.x == 42


# ---------------------------------------------------------------- случайный синглтон


def test_mutable_default_argument():
    assert plus_one() == [1]
    assert plus_one() == [1, 1]  # тот же список, что и в прошлый вызов
    assert plus_one([1, 2, 3]) == [1, 2, 3, 1]
    assert plus_one() == [1, 1, 1]
    assert plus_one.__defaults__[0] == [1, 1, 1]  # состояние живёт в самой функции
    assert plus_one_fixed() == [1]
    assert plus_one_fixed() == [1]


# ---------------------------------------------------------------- DI


class FakeClient(HttpClient):
    def __init__(self) -> None:
        self.base_url = "http://fake"


def test_di_makes_dependencies_replaceable():
    service = UserService(FakeClient(), clock=lambda: 1_700_000_000)
    assert service.profile_url(7) == "http://fake/users/7?ts=1700000000"


def test_composition_root_shares_one_client():
    app = build_app()
    assert app["users"].client is app["client"]
    assert build_app()["client"] is not app["client"]  # два приложения в одном процессе — легко
