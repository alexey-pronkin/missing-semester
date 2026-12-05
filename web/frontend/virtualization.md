# Виртуализация списков (windowing)

**Виртуализация** — рендерить в DOM только видимые строки длинного списка/таблицы (плюс небольшой буфер),
а при скролле подменять их содержимое.

50 000 строк через `.map()` = 50 000 DOM-узлов (а с ячейками — сотни тысяч) → вкладка тормозит или падает по памяти.
С виртуализацией в DOM живут ~25 строк, сколько бы ни было данных.

## Как работает

```text
┌──────────── контейнер: height 600px, overflow: auto ────────────┐
│ ┌──────────── распорка (sizer): height = count × rowHeight ───┐ │
│ │                                                              │ │
│ │   ┌─ строки start..end, transform: translateY(offsetY) ─┐    │ │
│ │   │ row 115 (overscan)                                  │    │ │
│ │   │ row 120  ← первая видимая                           │    │ │
│ │   │ ...                                                 │    │ │
│ │   │ row 139 (overscan)                                  │    │ │
│ │   └─────────────────────────────────────────────────────┘    │ │
│ └──────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

1. **Контейнер** со скроллом фиксированной высоты слушает `scroll` и читает `scrollTop`.
2. **Распорка** — пустой блок высотой всего списка (50 000 × 40px = 2 000 000px), чтобы скроллбар выглядел как у полного списка.
3. **Видимый диапазон:** `first = floor(scrollTop / rowHeight)`, `last = ceil((scrollTop + viewport) / rowHeight) - 1`.
4. **Overscan** — по несколько строк сверху и снизу, чтобы при быстром скролле не мелькали пустоты.
5. **Позиционирование** — отрисованный блок сдвигается `transform: translateY(...)` (композитинг на GPU, без пересчёта геометрии страницы).

### Ядро на чистом TS (запускаемый пример)

[examples/virtualization/virtual-window.ts](examples/virtualization/virtual-window.ts):

```ts
export function computeWindow({ count, rowHeight, viewportHeight, scrollTop, overscan = 5 }: WindowInput) {
  const totalHeight = count * rowHeight;
  if (count === 0) return { start: 0, end: -1, offsetY: 0, totalHeight };

  const firstVisible = Math.floor(scrollTop / rowHeight);
  const lastVisible = Math.ceil((scrollTop + viewportHeight) / rowHeight) - 1;

  const start = Math.max(0, firstVisible - overscan);
  const end = Math.min(count - 1, lastVisible + overscan);
  return { start, end, offsetY: start * rowHeight, totalHeight };
}
```

Для строк **разной высоты** формулы с делением не работают. Нужны префиксные суммы высот (`offsets[i]` — где начинается строка `i`)
и бинарный поиск строки по `scrollTop` — `buildOffsets` / `findIndexAt` в том же файле, O(log n) на кадр.
Библиотеки делают так же, только высоты сначала **оценивают**, а после рендера **замеряют** (`ResizeObserver`) и уточняют.

```bash
cd examples/virtualization && node --test   # Node ≥ 22.18 / 23.6 запускает .ts без флагов (type stripping)
```

## TanStack Virtual в React

Примеры — для `@tanstack/react-virtual` v3.

```tsx
import { useRef } from 'react';
import { useVirtualizer } from '@tanstack/react-virtual';

export const VirtualList = ({ rows }: { rows: string[] }) => {
  const parentRef = useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => 40,   // оценка высоты строки, px
    overscan: 5,
  });

  return (
    <div ref={parentRef} style={{ height: 600, overflow: 'auto' }}>
      <div style={{ height: virtualizer.getTotalSize(), position: 'relative' }}>
        {virtualizer.getVirtualItems().map((item) => (
          <div
            key={item.key}
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              width: '100%',
              height: item.size,
              transform: `translateY(${item.start}px)`,
            }}
          >
            {rows[item.index]}
          </div>
        ))}
      </div>
    </div>
  );
};
```

### Динамическая высота: `measureElement`

```tsx
{virtualizer.getVirtualItems().map((item) => (
  <div
    key={item.key}
    data-index={item.index}            // обязательно: по нему виртуализатор сопоставляет замер
    ref={virtualizer.measureElement}   // замер реальной высоты после рендера
    style={{ position: 'absolute', top: 0, left: 0, width: '100%', transform: `translateY(${item.start}px)` }}
  >
    {rows[item.index]}
  </div>
))}
```

Фиксированный `height` у строки не ставим — высоту даёт контент. `estimateSize` делаем ближе к средней, иначе скроллбар будет «прыгать».

### Бесконечная подгрузка: Virtual + `useInfiniteQuery`

```tsx
const { data, fetchNextPage, hasNextPage, isFetchingNextPage } = useInfiniteQuery({
  queryKey: ['logs'],
  queryFn: ({ pageParam, signal }) =>
    apiClient.get<Page<Log>>('/logs', { params: { cursor: pageParam, limit: 100 }, signal }).then(r => r.data),
  initialPageParam: null as string | null,
  getNextPageParam: (last) => last.next_cursor ?? undefined,
});

const rows = data?.pages.flatMap((p) => p.items) ?? [];

const virtualizer = useVirtualizer({
  count: hasNextPage ? rows.length + 1 : rows.length,   // +1 строка-лоадер
  getScrollElement: () => parentRef.current,
  estimateSize: () => 32,
  overscan: 10,
});

const items = virtualizer.getVirtualItems();

useEffect(() => {
  const last = items.at(-1);
  if (last && last.index >= rows.length - 1 && hasNextPage && !isFetchingNextPage) {
    fetchNextPage();
  }
}, [items, rows.length, hasNextPage, isFetchingNextPage, fetchNextPage]);
```

Данные грузятся чанками по 100, в DOM — только видимые. Для логов и лент лучше **курсорная** пагинация на бэкенде, а не `offset`.

С таблицами: TanStack Table даёт строки (`table.getRowModel().rows`), TanStack Virtual решает, какие из них рендерить.

## Виртуализация vs пагинация vs infinite scroll

| Подход | Как | Когда |
|---|---|---|
| Пагинация | Сервер отдаёт по 20–50, кнопки страниц | Админки, реестры: нужна ссылка на страницу, понятен объём |
| Infinite scroll без виртуализации | Дозагрузка в конец, всё копится в DOM | Короткие ленты (до 200–300 карточек) |
| Виртуализация (+ дозагрузка) | Чанки с сервера, в DOM только видимое | Таблицы 1000+ строк, логи, канбан, длинные Select-ы |

## Подводные камни

| Проблема | Почему | Что делать |
|---|---|---|
| Не работает Ctrl+F | Браузер ищет только по существующим DOM-узлам | Свой поиск: фильтр на бэкенде или по массиву + `scrollToIndex` |
| Прыгает скроллбар | Высоты строк разные, оценка неточна | `measureElement`, хорошая `estimateSize`, по возможности фиксированная высота |
| Сбрасывается состояние строки | При уходе из окна компонент размонтируется | Хранить состояние выше (по id строки) или в сторе |
| Доступность (a11y) | Скринридер не видит всех строк | `role="grid"`/`table`, `aria-rowcount` (полное число строк), `aria-rowindex` у каждой (с 1) |
| Липкие заголовки, группы | Позиционирование абсолютное | Поддержка в библиотеке (`rangeExtractor` в TanStack Virtual) или готовые компоненты (react-virtuoso) |
| Печать / экспорт | В DOM не всё | Экспорт с бэкенда (CSV/XLSX) |
| Скролл к элементу по якорю | Элемента нет в DOM | `virtualizer.scrollToIndex(i)` |

## Библиотеки

| Библиотека | Плюсы | Минусы |
|---|---|---|
| **TanStack Virtual** | Headless, лёгкая, вертикаль/горизонталь/грид, динамические высоты, стыкуется с TanStack Table | Разметку и стили пишешь сам |
| **react-virtuoso** | Готовые компоненты: разные высоты, группы, чаты (скролл снизу), infinite из коробки | Больше по размеру, меньше контроля над разметкой |
| **react-window** | Маленькая и быстрая; v2 (2025) переписана на хуки, есть `useDynamicRowHeight` | v1 была заточена под фиксированные размеры строк |
| Готовые гриды (AG Grid, MUI DataGrid) | Виртуализация встроена | Привязка к их API и дизайну |

## Источники

- [TanStack Virtual](https://tanstack.com/virtual/latest)
- [react-virtuoso](https://virtuoso.dev/)
- [TanStack Virtual — Virtualizer API](https://tanstack.com/virtual/latest/docs/api/virtualizer)
- [react-window](https://github.com/bvaughn/react-window)
- [web.dev — Virtualize large lists with react-window](https://web.dev/articles/virtualize-long-lists-react-window)
- [WAI-ARIA — `aria-rowcount`](https://www.w3.org/TR/wai-aria-1.2/#aria-rowcount)
- [Node.js — Running TypeScript natively](https://nodejs.org/en/learn/typescript/run-natively)
