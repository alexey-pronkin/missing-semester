# sorting

Вставками, вставками с бинарным поиском, слиянием, пирамидальная (Python и `heapq`), быстрая 3-way
и `sorted`. Тесты: корректность против `sorted`, устойчивость, вход не меняется.
Заметка: [sorting.md](../../sorting.md).

```bash
uv run --no-project --with pytest pytest -q -p no:cacheprovider
python bench.py   # 5 типов входа, n до 10^5, около 10 секунд
```
