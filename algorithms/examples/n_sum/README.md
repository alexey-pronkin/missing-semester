# n_sum

2Sum (LeetCode 1, 167), 3Sum (15), 4Sum (18): перебор, хеш, два указателя, k-Sum.
Тесты сравнивают все реализации с перебором на случайных входах. Заметка: [n-sum.md](../../problems/n-sum.md).

```bash
uv run --no-project --with pytest pytest -q -p no:cacheprovider
python bench.py   # таблица времени, несколько секунд
```
