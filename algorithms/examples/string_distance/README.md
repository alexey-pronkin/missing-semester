# string_distance

Хэмминг (строки и биты, LeetCode 461), Левенштейн (LeetCode 72) в трёх реализациях,
расстояние до ближайшего символа (LeetCode 821). Тесты проверяют метрические свойства
и сравнивают с перебором. Заметка: [string-distance.md](../../problems/string-distance.md).

```bash
uv run --no-project --with pytest pytest -q -p no:cacheprovider
python bench.py
```
