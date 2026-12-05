# singleton_patterns

Синглтон в Python: модуль, `__new__`, метакласс, декоратор, `functools.cache`, Borg,
изменяемый аргумент по умолчанию и альтернатива через DI. Тесты с потоками показывают,
какие варианты создают несколько экземпляров при гонке. Заметка: [singleton.md](../../singleton.md).

```bash
uv run --no-project --with pytest pytest -q -p no:cacheprovider
```
