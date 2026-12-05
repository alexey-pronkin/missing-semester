# Бинарный поиск: точное совпадение, lower/upper bound и переполнение

Бинарный поиск выглядит тривиально, но в нём легко ошибиться на единицу или зациклиться.
Мой первый вариант на Go содержал три бага сразу. Здесь — исправленная версия, границы
`lower_bound`/`upper_bound` и сравнение со стандартной библиотекой Go.
Код, тесты и бенчмарки: [examples/go_search](examples/go_search).

## Три варианта

| Функция | Что возвращает | Аналоги |
|---|---|---|
| `Search(nums, x)` | индекс любого вхождения `x` или -1 | [LeetCode 704](https://leetcode.com/problems/binary-search/) |
| `LowerBound(nums, x)` | первый `i`, где `nums[i] >= x`; точка вставки | `sort.SearchInts`, `slices.BinarySearch`, `bisect_left`, `std::lower_bound` |
| `UpperBound(nums, x)` | первый `i`, где `nums[i] > x` | `bisect_right`, `std::upper_bound` |

Число вхождений `x` равно `UpperBound - LowerBound`, диапазон равных — `[LowerBound, UpperBound)`.

## Инвариант вместо подгонки

Самый надёжный способ не ошибиться — выбрать интервал и держать инвариант.

```go
// полуоткрытый [lo, hi): всё левее lo < x, всё начиная с hi >= x
lo, hi := 0, len(nums)
for lo < hi {
	mid := int(uint(lo+hi) >> 1)
	if nums[mid] < x {
		lo = mid + 1
	} else {
		hi = mid
	}
}
return lo
```

| Интервал | Условие цикла | Сдвиг | Подходит для |
|---|---|---|---|
| закрытый `[lo, hi]` | `lo <= hi` | `lo = mid + 1`, `hi = mid - 1` | поиск точного совпадения с ранним выходом |
| полуоткрытый `[lo, hi)` | `lo < hi` | `lo = mid + 1`, `hi = mid` | границы (`lower`/`upper bound`), «первый `i`, где предикат истинен» |

## Мои баги в старой версии

```go
for left-right > 1 {          // left <= right всегда, условие ложно сразу: цикл не выполнялся
	middle = (left + right) / 2
	if target < nums[middle] {
		right = middle
	}
	if target > nums[middle] { // нет else: после right = middle сразу шли сюда
		left = middle
	} else {
		return middle          // ...и возвращали middle при target < nums[middle]
	}
}
if nums[left] == target {     // panic: index out of range на пустом срезе
```

Плюс отладочный `fmt.Println` внутри цикла. Единственный пример в `main` (`9` в `[-1, 0, 3, 5, 9, 12]`)
тоже не работал: цикл не выполнялся, `nums[0]` и `nums[5]` не равны 9, функция возвращала -1.
Тестов не было, а вывод я не сверял. Теперь есть табличные тесты и property-тест против
`sort.SearchInts`, `slices.BinarySearch` и линейного поиска на 2000 случайных срезах.

## Переполнение середины

`(lo + hi) / 2` переполняется, когда `lo + hi > MaxInt`. На 64-битном `int` это требует среза
длиннее 2^62 элементов, на практике недостижимо. Но в Java и C с 32-битным `int` баг реальный:
он жил в `java.util.Arrays.binarySearch` около девяти лет (статья Джошуа Блоха, 2006).

| Формула | Переполнение | Где используется |
|---|---|---|
| `(lo + hi) / 2` | да | старый код, многие учебники |
| `lo + (hi - lo) / 2` | нет при `0 <= lo <= hi` | классическое исправление |
| `int(uint(lo + hi) >> 1)` | нет: сумма двух неотрицательных `int` влезает в `uint` | `sort.Search` в Go |
| `(lo + hi) >>> 1` | нет | Java после исправления |

`TestMidOverflow` проверяет, что наивная формула на `MaxInt-10` и `MaxInt-2` даёт отрицательный
индекс, а две другие — правильную середину.

## Замеры

Apple M4, Go 1.27.4, `go test -run '^$' -bench=. -benchtime=200ms ./...` в
[examples/go_search](examples/go_search). Срез из чётных чисел, 1024 случайных запроса
(половина промахивается). Время одного поиска, нс.

| Реализация | n=8 | n=64 | n=1024 | n=2^20 |
|---|---:|---:|---:|---:|
| линейный поиск | 3.1 | 15.7 | 214 | — |
| `Search` (закрытый интервал) | 4.1 | 6.1 | 10.1 | 19.1 |
| `LowerBound` | 4.1 | 6.7 | 10.6 | 19.1 |
| `sort.SearchInts` | 3.6 | 6.2 | 9.4 | 17.3 |
| `sort.Search` с замыканием | 3.5 | 6.1 | 9.4 | 17.6 |
| `slices.BinarySearch` | 4.6 | 7.4 | 10.7 | 19.6 |

Выводы:

- Линейный поиск выигрывает только на крошечных срезах (n=8): последовательный доступ к памяти и
  предсказуемые ветвления. Уже на 64 элементах бинарный быстрее в 2.5 раза.
- Все бинарные реализации в пределах 10-15% друг от друга: стоимость определяет число шагов
  (log2 n) и промахи кеша на больших срезах, а не детали кода. На 2^20 элементах (8 МБ) время
  растёт быстрее, чем log n: первые шаги прыгают по памяти далеко и промахиваются мимо кеша.
- Писать свой бинарный поиск на Go незачем: `sort.SearchInts` и `slices.BinarySearch` (Go 1.21+)
  не медленнее. Свой нужен, только когда предикат нестандартный — и тогда есть `sort.Search`.

## Источники

- [Extra, Extra - Read All About It: Nearly All Binary Searches and Mergesorts are Broken](https://research.google/blog/extra-extra-read-all-about-it-nearly-all-binary-searches-and-mergesorts-are-broken/), Joshua Bloch, 2006
- [sort.Search](https://pkg.go.dev/sort#Search), [slices.BinarySearch](https://pkg.go.dev/slices#BinarySearch)
- [bisect](https://docs.python.org/3/library/bisect.html)
- [LeetCode 704. Binary Search](https://leetcode.com/problems/binary-search/)
