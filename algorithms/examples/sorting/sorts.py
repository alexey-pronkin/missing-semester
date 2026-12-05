"""Сортировки: insertion, binary insertion, merge, heap, quick и встроенный sorted (Timsort/Powersort).

Все функции возвращают новый список и не меняют вход. Заметка: algorithms/sorting.md.
"""

from __future__ import annotations

import bisect
import heapq
import random
from collections.abc import Callable, Sequence
from typing import Any, Protocol, TypeVar


class Comparable(Protocol):
    def __lt__(self, other: Any, /) -> bool: ...


T = TypeVar("T", bound=Comparable)


def insertion_sort(items: Sequence[T]) -> list[T]:
    """Сортировка вставками: элемент сдвигается влево, пока предыдущий больше.

    Время O(n^2) в худшем и среднем, O(n) на почти отсортированном входе.
    Память O(1) дополнительно (без учёта копии). Устойчивая.
    """
    a = list(items)
    for i in range(1, len(a)):
        x = a[i]
        j = i - 1
        while j >= 0 and x < a[j]:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = x
    return a


def binary_insertion_sort(items: Sequence[T]) -> list[T]:
    """Вставки с бинарным поиском места (bisect.insort_right).

    Сравнений O(n log n), но сдвигов по-прежнему O(n^2). Сдвиг делает memmove внутри
    list.insert, поэтому на практике это в разы быстрее обычных вставок. Устойчивая
    (insort_right ставит равный элемент после уже вставленных).
    """
    a: list[T] = []
    for x in items:
        bisect.insort_right(a, x)
    return a


def merge_sort(items: Sequence[T]) -> list[T]:
    """Сортировка слиянием сверху вниз. Время O(n log n) всегда, память O(n). Устойчивая."""
    a = list(items)
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    left, right = merge_sort(a[:mid]), merge_sort(a[mid:])
    out: list[T] = []
    i = j = 0
    while i < len(left) and j < len(right):
        if right[j] < left[i]:  # строго меньше: при равенстве берём левый, это даёт устойчивость
            out.append(right[j])
            j += 1
        else:
            out.append(left[i])
            i += 1
    out.extend(left[i:])
    out.extend(right[j:])
    return out


def heap_sort(items: Sequence[T]) -> list[T]:
    """Пирамидальная сортировка на месте (max-heap и просеивание вниз).

    Время O(n log n) всегда, память O(1) дополнительно. Неустойчивая.
    """
    a = list(items)
    n = len(a)

    def sift_down(root: int, end: int) -> None:
        while (child := 2 * root + 1) < end:
            if child + 1 < end and a[child] < a[child + 1]:
                child += 1
            if not a[root] < a[child]:
                return
            a[root], a[child] = a[child], a[root]
            root = child

    for root in range(n // 2 - 1, -1, -1):
        sift_down(root, n)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        sift_down(0, end)
    return a


def heapq_sort(items: Sequence[T]) -> list[T]:
    """Пирамида из стандартного heapq (реализован на C): heapify + n раз heappop.

    Время O(n log n), память O(n). Неустойчивая.
    """
    h = list(items)
    heapq.heapify(h)
    return [heapq.heappop(h) for _ in range(len(h))]


def quick_sort(items: Sequence[T], rng: random.Random | None = None) -> list[T]:
    """Быстрая сортировка: случайный опорный элемент, разбиение на три части (<, ==, >).

    Время O(n log n) в среднем, O(n^2) в худшем (с вероятностью, исчезающе малой
    при случайном pivot). Трёхчастное разбиение спасает на входах с повторами.
    Память O(n) в этой версии со списками. Устойчивая именно в этой версии со списками.
    """
    rng = rng or random.Random(0)
    a = list(items)
    if len(a) <= 1:
        return a
    pivot = a[rng.randrange(len(a))]
    less = [x for x in a if x < pivot]
    equal = [x for x in a if not x < pivot and not pivot < x]
    greater = [x for x in a if pivot < x]
    return quick_sort(less, rng) + equal + quick_sort(greater, rng)


def builtin_sorted(items: Sequence[T]) -> list[T]:
    """Встроенный sorted: Timsort, с Python 3.11 — Powersort-правило слияния серий.

    Время O(n log n), O(n) на уже упорядоченных сериях; реализован на C. Устойчивый.
    """
    return sorted(items)


SORTS: dict[str, Callable[[Sequence[Any]], list[Any]]] = {
    "insertion": insertion_sort,
    "binary insertion": binary_insertion_sort,
    "merge": merge_sort,
    "heap (python)": heap_sort,
    "heapq (C)": heapq_sort,
    "quick 3-way": quick_sort,
    "sorted (Timsort)": builtin_sorted,
}
STABLE = {"insertion", "binary insertion", "merge", "quick 3-way", "sorted (Timsort)"}
