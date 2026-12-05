# Python

Заметки о языке: идиомы, паттерны и их ловушки. Код к заметкам лежит в [examples](examples)
и проверяется тестами.

| Заметка | О чём | Пример |
|---|---|---|
| [Синглтон](singleton.md) | модуль, `__new__`, метакласс, декоратор, `functools.cache`; потокобезопасность, double-checked locking, почему лучше DI | [singleton_patterns](examples/singleton_patterns) |

Связанное: [DI в FastAPI и Django](../web/backend/01-dependency-injection.md),
[алгоритмы с бенчмарками на Python](../algorithms/README.md).

## Как запускать

```bash
cd python/examples/singleton_patterns && uv run --no-project --with pytest pytest -q -p no:cacheprovider
```
