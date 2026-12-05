"""Семейство задач n-sum: 2Sum, 3Sum, 4Sum.

Каждая задача решена несколькими способами, чтобы сравнить их в тестах и бенчмарках
(см. bench.py и заметку algorithms/problems/n-sum.md).

Все функции 3Sum/4Sum возвращают список уникальных комбинаций значений (не индексов);
порядок комбинаций и порядок чисел внутри не гарантируется, для сравнения есть canon().
Входной список функции не меняют.
"""

from __future__ import annotations

import itertools
from collections import Counter
from collections.abc import Iterable, Sequence

Quad = tuple[int, int, int, int]


def canon(combos: Iterable[Sequence[int]]) -> list[tuple[int, ...]]:
    """Каноничная форма ответа: каждая комбинация отсортирована, список отсортирован."""
    return sorted(tuple(sorted(c)) for c in combos)


# ---------------------------------------------------------------- 2Sum


def two_sum_brute(nums: Sequence[int], target: int) -> tuple[int, int] | None:
    """LeetCode 1. Two Sum: https://leetcode.com/problems/two-sum/

    Найти индексы i < j, такие что nums[i] + nums[j] == target.
    Перебор всех пар. Время O(n^2), память O(1).
    """
    n = len(nums)
    for i in range(n):
        for j in range(i + 1, n):
            if nums[i] + nums[j] == target:
                return i, j
    return None


def two_sum_hash(nums: Sequence[int], target: int) -> tuple[int, int] | None:
    """LeetCode 1. Two Sum, один проход со словарём «значение -> индекс».

    Время O(n) в среднем, память O(n).
    """
    seen: dict[int, int] = {}
    for j, x in enumerate(nums):
        i = seen.get(target - x)
        if i is not None:
            return i, j
        seen.setdefault(x, j)
    return None


def two_sum_sorted(nums: Sequence[int], target: int) -> tuple[int, int] | None:
    """LeetCode 167. Two Sum II - Input Array Is Sorted:
    https://leetcode.com/problems/two-sum-ii-input-array-is-sorted/

    Вход уже отсортирован по неубыванию. Два указателя сходятся с краёв.
    Время O(n), память O(1). Индексы 0-based (на LeetCode — 1-based).
    """
    lo, hi = 0, len(nums) - 1
    while lo < hi:
        s = nums[lo] + nums[hi]
        if s == target:
            return lo, hi
        if s < target:
            lo += 1
        else:
            hi -= 1
    return None


def two_sum_sort_two_pointers(nums: Sequence[int], target: int) -> tuple[int, int] | None:
    """LeetCode 1 через сортировку индексов и два указателя.

    Время O(n log n), память O(n) под перестановку индексов.
    """
    order = sorted(range(len(nums)), key=nums.__getitem__)
    lo, hi = 0, len(order) - 1
    while lo < hi:
        s = nums[order[lo]] + nums[order[hi]]
        if s == target:
            i, j = order[lo], order[hi]
            return (i, j) if i < j else (j, i)
        if s < target:
            lo += 1
        else:
            hi -= 1
    return None


# ---------------------------------------------------------------- 3Sum


def three_sum_brute(nums: Sequence[int], target: int = 0) -> list[tuple[int, int, int]]:
    """LeetCode 15. 3Sum: https://leetcode.com/problems/3sum/

    Все уникальные тройки с суммой target (на LeetCode target = 0).
    Перебор всех троек + множество для дедупликации. Время O(n^3), память O(ответ).
    """
    found = {tuple(sorted(c)) for c in itertools.combinations(nums, 3) if sum(c) == target}
    return list(found)  # type: ignore[arg-type]


def three_sum_hash(nums: Sequence[int], target: int = 0) -> list[tuple[int, int, int]]:
    """3Sum: фиксируем первый элемент, для остатка решаем 2Sum множеством.

    Время O(n^2) в среднем, память O(n).
    """
    a = sorted(nums)
    found: set[tuple[int, int, int]] = set()
    for i in range(len(a) - 2):
        if i > 0 and a[i] == a[i - 1]:
            continue
        seen: set[int] = set()
        for x in a[i + 1 :]:
            y = target - a[i] - x
            if y in seen:
                found.add((a[i], y, x))  # a отсортирован, поэтому a[i] <= y <= x
            seen.add(x)
    return list(found)


def three_sum_two_pointers(nums: Sequence[int], target: int = 0) -> list[tuple[int, int, int]]:
    """3Sum: сортировка + два указателя, дубликаты пропускаются без множества.

    Время O(n^2), память O(n) под отсортированную копию.
    """
    a = sorted(nums)
    n = len(a)
    res: list[tuple[int, int, int]] = []
    for i in range(n - 2):
        if i > 0 and a[i] == a[i - 1]:
            continue
        if a[i] * 3 > target:  # дальше только больше
            break
        lo, hi = i + 1, n - 1
        while lo < hi:
            s = a[i] + a[lo] + a[hi]
            if s < target:
                lo += 1
            elif s > target:
                hi -= 1
            else:
                res.append((a[i], a[lo], a[hi]))
                lo += 1
                hi -= 1
                while lo < hi and a[lo] == a[lo - 1]:
                    lo += 1
                while lo < hi and a[hi] == a[hi + 1]:
                    hi -= 1
    return res


# ---------------------------------------------------------------- 4Sum
# LeetCode 18. 4Sum: https://leetcode.com/problems/4sum/
# Ниже мои старые решения из 3sum.py (там на самом деле был 4Sum), с исправленными багами.


def four_sum_brute(nums: Sequence[int], target: int) -> list[Quad]:
    """Перебор всех четвёрок. Время O(n^4), память O(ответ).

    В старой версии индексы считались вручную через enumerate(..., 1) и срезы;
    combinations делает то же самое без арифметики индексов.
    """
    found = {tuple(sorted(c)) for c in itertools.combinations(nums, 4) if sum(c) == target}
    return list(found)  # type: ignore[arg-type]


def four_sum_capped_brute(nums: Sequence[int], target: int) -> list[Quad]:
    """«Умный» перебор: каждое значение оставляем не более 4 раз, затем перебираем.

    Помогает на входах с большим числом повторов ([2] * 200). В худшем случае
    (все значения разные) остаётся O(n^4).

    Баги старой версии: list.sort() у dict_items (такого метода нет), lambda вместо key=,
    индекс right = len(nums) за пределами списка, перепутанные переменные в генераторе.
    """
    capped = [x for x, k in sorted(Counter(nums).items()) for _ in range(min(k, 4))]
    return four_sum_brute(capped, target)


def four_sum_k_sum(nums: Sequence[int], target: int) -> list[Quad]:
    """Обобщённый k-Sum: рекурсия сводит k к 2, база — два указателя.

    Время O(n^(k-1)) = O(n^3) для k = 4, память O(k) на стек рекурсии.
    Отсечение: если target вне [k * min, k * max] на текущем отрезке, дальше не идём.
    """
    a = sorted(nums)
    results: list[Quad] = []

    def k_sum(lo: int, hi: int, target: int, k: int, prefix: tuple[int, ...]) -> None:
        if hi - lo + 1 < k or target < a[lo] * k or target > a[hi] * k:
            return
        if k == 2:
            while lo < hi:
                s = a[lo] + a[hi]
                if s == target:
                    results.append((*prefix, a[lo], a[hi]))  # type: ignore[arg-type]
                    lo += 1
                    while lo < hi and a[lo] == a[lo - 1]:
                        lo += 1
                elif s < target:
                    lo += 1
                else:
                    hi -= 1
            return
        for i in range(lo, hi + 1):
            if i == lo or a[i] != a[i - 1]:
                k_sum(i + 1, hi, target - a[i], k - 1, (*prefix, a[i]))

    if len(a) >= 4:
        k_sum(0, len(a) - 1, target, 4, ())
    return results


def four_sum_two_pointers(nums: Sequence[int], target: int) -> list[Quad]:
    """Два вложенных цикла + два указателя, дубликаты пропускаются по соседям.

    Время O(n^3), память O(n) под отсортированную копию.
    """
    a = sorted(nums)
    n = len(a)
    res: list[Quad] = []
    for i in range(n - 3):
        if i > 0 and a[i] == a[i - 1]:
            continue
        for j in range(i + 1, n - 2):
            if j > i + 1 and a[j] == a[j - 1]:
                continue
            lo, hi = j + 1, n - 1
            while lo < hi:
                s = a[i] + a[j] + a[lo] + a[hi]
                if s < target:
                    lo += 1
                elif s > target:
                    hi -= 1
                else:
                    res.append((a[i], a[j], a[lo], a[hi]))
                    while lo < hi and a[lo] == a[lo + 1]:
                        lo += 1
                    while lo < hi and a[hi] == a[hi - 1]:
                        hi -= 1
                    lo += 1
                    hi -= 1
    return res


def four_sum_two_pointers_set(nums: Sequence[int], target: int) -> list[Quad]:
    """То же O(n^3), но дубликаты отсекаются множеством, а не пропуском соседей.

    Проще написать, но внешние циклы проходят и по повторам, поэтому медленнее
    на входах с повторами.
    """
    a = sorted(nums)
    n = len(a)
    found: set[Quad] = set()
    for i in range(n):
        for j in range(i + 1, n):
            lo, hi = j + 1, n - 1
            while lo < hi:
                s = a[i] + a[j] + a[lo] + a[hi]
                if s == target:
                    found.add((a[i], a[j], a[lo], a[hi]))
                    lo += 1
                    hi -= 1
                elif s > target:
                    hi -= 1
                else:
                    lo += 1
    return list(found)


def four_sum_counter_dedupe(nums: Sequence[int], target: int) -> list[Quad]:
    """Антипример: дедупликация через список Counter-ов.

    Проверка `c not in seen` идёт линейно по списку, поэтому время
    O(n^3 * r), где r — число найденных четвёрок. Баг старой версии: внутренний цикл
    начинался с j = i, и только условие i != j спасало от повторного использования
    элемента; цепочка i != j != l != h при этом проверяет не все пары.
    """
    a = sorted(nums)
    n = len(a)
    res: list[Quad] = []
    seen: list[Counter[int]] = []
    for i in range(n):
        for j in range(i + 1, n - 1):
            lo, hi = j + 1, n - 1
            while lo < hi:
                s = a[i] + a[j] + a[lo] + a[hi]
                if s == target:
                    quad = (a[i], a[j], a[lo], a[hi])
                    c = Counter(quad)
                    if c not in seen:
                        seen.append(c)
                        res.append(quad)
                    lo += 1
                elif s > target:
                    hi -= 1
                else:
                    lo += 1
    return res


TWO_SUM = {
    "brute O(n^2)": two_sum_brute,
    "hash O(n)": two_sum_hash,
    "sort+2ptr O(n log n)": two_sum_sort_two_pointers,
}
THREE_SUM = {
    "brute O(n^3)": three_sum_brute,
    "hash O(n^2)": three_sum_hash,
    "2ptr O(n^2)": three_sum_two_pointers,
}
FOUR_SUM = {
    "brute O(n^4)": four_sum_brute,
    "capped brute": four_sum_capped_brute,
    "k-sum O(n^3)": four_sum_k_sum,
    "2ptr O(n^3)": four_sum_two_pointers,
    "2ptr+set O(n^3)": four_sum_two_pointers_set,
    "Counter dedupe": four_sum_counter_dedupe,
}
