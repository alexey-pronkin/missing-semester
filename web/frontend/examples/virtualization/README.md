# virtualization

Ядро виртуализации списка без библиотек: какие строки рендерить и куда их сдвинуть.

- `computeWindow` — фиксированная высота строки: видимый диапазон + overscan + `translateY`.
- `buildOffsets` / `findIndexAt` — разная высота строк: префиксные суммы + бинарный поиск.

Теория и пример на TanStack Virtual: [../../virtualization.md](../../virtualization.md).

```bash
node --test   # Node >= 23.6 запускает .ts без сборки
```
