// Package search — бинарный поиск: точное совпадение, lower/upper bound и
// безопасное от переполнения вычисление середины.
//
// Заметка: algorithms/binary-search.md.
package search

// Search возвращает индекс target в отсортированном по возрастанию nums или -1.
// Если target встречается несколько раз, возвращает любой из индексов.
//
// LeetCode 704. Binary Search: https://leetcode.com/problems/binary-search/
// Время O(log n), память O(1).
//
// Старая версия (algorithms/search/binary_search.go) содержала три бага:
//   - условие цикла left-right > 1 ложно с самого начала, цикл не выполнялся ни разу;
//   - после right = middle второе if сразу делало left = middle или return,
//     то есть ветки не были взаимоисключающими (не хватало else);
//   - на пустом срезе обращение к nums[left] паниковало.
func Search(nums []int, target int) int {
	lo, hi := 0, len(nums)-1 // закрытый интервал [lo, hi]
	for lo <= hi {
		mid := lo + (hi-lo)/2 // не (lo+hi)/2: сумма может переполнить int
		switch {
		case nums[mid] < target:
			lo = mid + 1
		case nums[mid] > target:
			hi = mid - 1
		default:
			return mid
		}
	}
	return -1
}

// LowerBound возвращает первый индекс i, для которого nums[i] >= target,
// или len(nums), если такого нет. Это точка вставки target с сохранением порядка
// (аналог bisect_left в Python и std::lower_bound в C++).
func LowerBound(nums []int, target int) int {
	lo, hi := 0, len(nums) // полуоткрытый интервал [lo, hi)
	for lo < hi {
		mid := int(uint(lo+hi) >> 1) // так середину считает sort.Search
		if nums[mid] < target {
			lo = mid + 1
		} else {
			hi = mid
		}
	}
	return lo
}

// UpperBound возвращает первый индекс i, для которого nums[i] > target,
// или len(nums). Аналог bisect_right и std::upper_bound.
// Число вхождений target равно UpperBound - LowerBound.
func UpperBound(nums []int, target int) int {
	lo, hi := 0, len(nums)
	for lo < hi {
		mid := int(uint(lo+hi) >> 1)
		if nums[mid] <= target {
			lo = mid + 1
		} else {
			hi = mid
		}
	}
	return lo
}

// MidNaive и MidSafe вынесены отдельно, чтобы показать переполнение в тесте.
func MidNaive(lo, hi int) int { return (lo + hi) / 2 }

// MidSafe не переполняется при 0 <= lo <= hi.
func MidSafe(lo, hi int) int { return lo + (hi-lo)/2 }

// MidUnsigned — вариант из sort.Search: сумма двух неотрицательных int
// помещается в uint, сдвиг на 1 делит её пополам.
func MidUnsigned(lo, hi int) int { return int(uint(lo+hi) >> 1) }

// Linear — линейный поиск для сравнения: на маленьких срезах он конкурирует
// с бинарным, потому что идёт по памяти последовательно и предсказуемо ветвится.
func Linear(nums []int, target int) int {
	for i, x := range nums {
		if x == target {
			return i
		}
	}
	return -1
}
