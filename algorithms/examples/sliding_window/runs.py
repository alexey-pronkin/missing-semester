"""Задачи на серии одинаковых элементов и скользящее окно.

Мои старые решения (consecutive-characters.py, max-consecutive-ones.py,
longest-subarray-of-1s-after-deleting-one-element.py) с исправленными краевыми случаями,
плюс альтернативы для сравнения. Заметка: algorithms/problems/sliding-window.md.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence

# ---------------------------------------------------------------- LeetCode 1446


def max_power(s: str) -> int:
    """LeetCode 1446. Consecutive Characters:
    https://leetcode.com/problems/consecutive-characters/

    Длина самой длинной серии одинаковых символов. Один проход: время O(n), память O(1).
    Старая версия возвращала -1 для пустой строки, теперь 0.
    """
    best = cur = 0
    prev = None
    for ch in s:
        cur = cur + 1 if ch == prev else 1
        prev = ch
        best = max(best, cur)
    return best


def max_power_groupby(s: str) -> int:
    """То же через itertools.groupby: короче, цикл по группам идёт в C."""
    return max((sum(1 for _ in g) for _, g in itertools.groupby(s)), default=0)


# ---------------------------------------------------------------- LeetCode 485


def max_ones_index(nums: Sequence[int]) -> int:
    """LeetCode 485. Max Consecutive Ones: https://leetcode.com/problems/max-consecutive-ones/

    Самая длинная серия единиц. Первая моя версия: проход по индексам.
    Время O(n), память O(1). Для пустого входа теперь 0 (было -1).
    """
    best = cur = 0
    for i in range(len(nums)):
        cur = cur + 1 if nums[i] else 0
        if cur > best:
            best = cur
    return best


def max_ones_iter(nums: Sequence[int]) -> int:
    """Вторая версия: проход по значениям без индексов. Время O(n), память O(1)."""
    best = cur = 0
    for x in nums:
        cur = cur + 1 if x else 0
        if cur > best:
            best = cur
    return best


def max_ones_split(nums: Sequence[int]) -> int:
    """Трюк для Python: склеить в строку и разбить по нулям, всё делает C-код.

    Время O(n), память O(n). Работает только для входа из 0 и 1.
    """
    return max(map(len, "".join(map(str, nums)).split("0")), default=0)


# ---------------------------------------------------------------- LeetCode 1493


def longest_after_delete_restart(nums: Sequence[int]) -> int:
    """LeetCode 1493. Longest Subarray of 1's After Deleting One Element:
    https://leetcode.com/problems/longest-subarray-of-1s-after-deleting-one-element/

    Удалить ровно один элемент и вернуть длину самой длинной подпоследовательности
    подряд идущих единиц. Моя первая версия: на втором нуле откатываемся к позиции
    после первого нуля и считаем заново.

    Время O(n): каждый отрезок между нулями проходится не больше двух раз. Память O(1).
    Исправлено: для пустого входа было -2, теперь 0.
    """
    best = 0
    first_zero = -1
    cur = 0
    seen_zero = False
    i = 0
    while i < len(nums):
        if nums[i] == 0:
            if seen_zero:
                i = first_zero + 1
                seen_zero = False
                cur = 0
            else:
                seen_zero = True
                first_zero = i
                i += 1
        else:
            cur += 1
            i += 1
        best = max(best, cur)
    if first_zero == -1:  # нулей нет: удалить придётся единицу
        return max(best - 1, 0)
    return best


def longest_after_delete_window(nums: Sequence[int]) -> int:
    """Скользящее окно, в котором не больше одного нуля.

    Ответ — максимальная длина окна минус 1 (удалённый элемент). Время O(n), память O(1).
    Обобщается на «не больше k нулей» (LeetCode 1004).
    """
    left = zeros = best = 0
    for right, x in enumerate(nums):
        zeros += x == 0
        while zeros > 1:
            zeros -= nums[left] == 0
            left += 1
        best = max(best, right - left)  # длина окна right - left + 1, минус один
    return best


def longest_after_delete_runs(nums: Sequence[int]) -> int:
    """Храним длину текущей серии единиц и предыдущей (до последнего нуля).

    Ответ — max(prev + cur). Время O(n), память O(1).
    """
    prev = cur = best = 0
    for x in nums:
        if x:
            cur += 1
        else:
            prev, cur = cur, 0
        best = max(best, prev + cur)
    return best if 0 in nums else max(len(nums) - 1, 0)


def longest_after_delete_brute(nums: Sequence[int]) -> int:
    """Эталон для тестов: удаляем каждый элемент и ищем серию. Время O(n^2)."""
    return max(
        (max_ones_iter([*nums[:i], *nums[i + 1 :]]) for i in range(len(nums))),
        default=0,
    )


MAX_POWER = {"loop": max_power, "groupby": max_power_groupby}
MAX_ONES = {"index loop": max_ones_index, "iter loop": max_ones_iter, "str.split": max_ones_split}
LONGEST_AFTER_DELETE = {
    "brute O(n^2)": longest_after_delete_brute,
    "restart": longest_after_delete_restart,
    "window": longest_after_delete_window,
    "prev+cur runs": longest_after_delete_runs,
}
