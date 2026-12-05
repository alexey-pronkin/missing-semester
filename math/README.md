# Math

Заметки по математике. Линейная алгебра лежит отдельно: [../1_algebra](../1_algebra).

| Заметка | О чём |
|---|---|
| [Задача про фрукты](fruit-problem.md) | $\frac{a}{b+c}+\frac{b}{a+c}+\frac{c}{a+b}=4$: от раскрытия скобок до эллиптической кривой и 80-значного ответа |
| [Сжатие теорий](theory-compression.md) | Математика как legacy code: универсальные идеи, попытки унификации, MDL-цель для «рефакторинга» математики |

## Примеры

```bash
python3 math/examples/fruit_problem.py
cd math/examples && uv run --no-project --with pytest pytest -q
```
