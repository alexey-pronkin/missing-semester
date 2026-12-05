// Ядро виртуализации списка "на пальцах": какие строки рендерить и куда их сдвинуть.
// То же самое внутри делают TanStack Virtual / react-window (плюс замеры, скролл к индексу и т.д.).

export interface WindowInput {
  count: number; // всего строк (например, 50_000)
  rowHeight: number; // фиксированная высота строки, px
  viewportHeight: number; // высота контейнера со скроллом, px
  scrollTop: number; // текущая прокрутка, px
  overscan?: number; // буфер строк сверху/снизу, чтобы не мигало при быстром скролле
}

export interface WindowResult {
  start: number; // первый индекс для рендера (включительно)
  end: number; // последний индекс (включительно)
  offsetY: number; // translateY для первой отрисованной строки
  totalHeight: number; // высота "распорки", чтобы скроллбар был как у полного списка
}

export function computeWindow({
  count,
  rowHeight,
  viewportHeight,
  scrollTop,
  overscan = 5,
}: WindowInput): WindowResult {
  const totalHeight = count * rowHeight;
  if (count === 0) return { start: 0, end: -1, offsetY: 0, totalHeight };

  const firstVisible = Math.floor(scrollTop / rowHeight);
  const lastVisible = Math.ceil((scrollTop + viewportHeight) / rowHeight) - 1;

  const start = Math.max(0, firstVisible - overscan);
  const end = Math.min(count - 1, lastVisible + overscan);
  return { start, end, offsetY: start * rowHeight, totalHeight };
}

// Для строк разной высоты: префиксные суммы + бинарный поиск по offset.
export function buildOffsets(heights: number[]): number[] {
  const offsets = new Array<number>(heights.length + 1);
  offsets[0] = 0;
  for (let i = 0; i < heights.length; i++) offsets[i + 1] = offsets[i] + heights[i];
  return offsets;
}

export function findIndexAt(offsets: number[], y: number): number {
  let lo = 0;
  let hi = offsets.length - 2;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (offsets[mid] <= y) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}
