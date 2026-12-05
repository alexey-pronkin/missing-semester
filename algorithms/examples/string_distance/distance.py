"""Расстояния на строках: Хэмминг, Левенштейн и расстояние до ближайшего символа.

Заметка: algorithms/problems/string-distance.md.
"""

from __future__ import annotations

import operator
from functools import lru_cache

# ---------------------------------------------------------------- Хэмминг


def hamming_zip(a: str, b: str) -> int:
    """Расстояние Хэмминга: число позиций, где строки одинаковой длины различаются.

    Время O(n), память O(1).
    """
    if len(a) != len(b):
        raise ValueError("расстояние Хэмминга определено только для строк одной длины")
    return sum(x != y for x, y in zip(a, b))


def hamming_map(a: str, b: str) -> int:
    """То же через map(operator.ne): без генератора, сравнения идут из C. Время O(n)."""
    if len(a) != len(b):
        raise ValueError("расстояние Хэмминга определено только для строк одной длины")
    return sum(map(operator.ne, a, b))


def hamming_bits(x: int, y: int) -> int:
    """LeetCode 461. Hamming Distance: https://leetcode.com/problems/hamming-distance/

    Число различающихся битов двух неотрицательных чисел: popcount(x XOR y).
    int.bit_count() есть с Python 3.10. Время O(число битов / 64) на машинных словах.
    """
    if x < 0 or y < 0:
        raise ValueError("ожидаются неотрицательные числа")
    return (x ^ y).bit_count()


# ---------------------------------------------------------------- Левенштейн


def levenshtein_brute(a: str, b: str) -> int:
    """Эталон для тестов: прямая рекурсия по определению. Время O(3^(n+m)).

    Операции: вставка, удаление, замена символа, каждая стоит 1.
    """
    if not a or not b:
        return len(a) + len(b)
    if a[0] == b[0]:
        return levenshtein_brute(a[1:], b[1:])
    return 1 + min(
        levenshtein_brute(a[1:], b),  # удалить a[0]
        levenshtein_brute(a, b[1:]),  # вставить b[0]
        levenshtein_brute(a[1:], b[1:]),  # заменить a[0] на b[0]
    )


def levenshtein_memo(a: str, b: str) -> int:
    """Та же рекурсия сверху вниз с мемоизацией по индексам. Время и память O(n*m).

    Глубина рекурсии до n + m: при длинах около 500 упрётся в sys.getrecursionlimit().
    """

    @lru_cache(maxsize=None)
    def d(i: int, j: int) -> int:
        if i == len(a) or j == len(b):
            return len(a) - i + len(b) - j
        if a[i] == b[j]:
            return d(i + 1, j + 1)
        return 1 + min(d(i + 1, j), d(i, j + 1), d(i + 1, j + 1))

    return d(0, 0)


def levenshtein_matrix(a: str, b: str) -> int:
    """LeetCode 72. Edit Distance: https://leetcode.com/problems/edit-distance/

    Классическая таблица Вагнера-Фишера (n+1) x (m+1) снизу вверх.
    Время O(n*m), память O(n*m). Таблица нужна, если надо восстановить сами правки.
    """
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = a[i - 1] != b[j - 1]
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    return dp[n][m]


def levenshtein_two_rows(a: str, b: str) -> int:
    """Та же таблица, но храним только предыдущую строку. Время O(n*m), память O(min(n, m))."""
    if len(a) < len(b):
        a, b = b, a  # строка таблицы по более короткой строке
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------------------------------------------------------------- LeetCode 821


def nearest_char_brute(s: str, c: str) -> list[int]:
    """Эталон: для каждой позиции перебираем все вхождения c. Время O(n * k)."""
    positions = [i for i, ch in enumerate(s) if ch == c]
    if not positions:
        raise ValueError("символ c должен встречаться в s")
    return [min(abs(i - p) for p in positions) for i in range(len(s))]


def nearest_char_original(s: str, c: str) -> list[int]:
    """LeetCode 821. Shortest Distance to a Character:
    https://leetcode.com/problems/shortest-distance-to-a-character/

    Для каждой позиции s вернуть расстояние до ближайшего вхождения символа c.
    Это моё старое решение из файла hamming_distance.py (к Хэммингу задача отношения
    не имеет): один проход, расстояние меняется на +-1 относительно соседа, а на середине
    между двумя вхождениями переключаемся на следующее. Время O(n), память O(n).

    Комментарий из старого файла: «ошибка была в том, что при равенстве не переключал
    на следующий индекс» — то есть при i ровно на середине между вхождениями.
    Здесь это уже исправлено, property-тест против перебора это подтверждает.
    """
    positions = [i for i, ch in enumerate(s) if ch == c]
    if not positions:
        raise ValueError("символ c должен встречаться в s")
    m = len(s)
    res = [0] * m
    res[0] = positions[0]
    k = 0
    for i in range(1, m):
        if i <= positions[k]:
            res[i] = res[i - 1] - 1
        elif k + 1 < len(positions):
            mid = (positions[k] + positions[k + 1]) / 2
            if i < mid:
                res[i] = res[i - 1] + 1
            elif i == mid:
                k += 1
                res[i] = res[i - 1] + 1
            else:
                k += 1
                res[i] = res[i - 1]
        else:
            res[i] = res[i - 1] + 1
    return res


def nearest_char_two_pass(s: str, c: str) -> list[int]:
    """Два прохода: слева направо — расстояние до последнего c слева,
    справа налево — минимум с расстоянием до ближайшего c справа. Время O(n), память O(n).
    Проще доказать корректность, чем у однопроходного варианта.
    """
    if c not in s:
        raise ValueError("символ c должен встречаться в s")
    n = len(s)
    inf = n  # больше любого реального расстояния
    res = [0] * n
    last = -inf
    for i, ch in enumerate(s):
        if ch == c:
            last = i
        res[i] = i - last
    last = 2 * n
    for i in range(n - 1, -1, -1):
        if s[i] == c:
            last = i
        res[i] = min(res[i], last - i)
    return res


HAMMING = {"zip+genexpr": hamming_zip, "map(operator.ne)": hamming_map}
LEVENSHTEIN = {
    "memo (top-down)": levenshtein_memo,
    "matrix": levenshtein_matrix,
    "two rows": levenshtein_two_rows,
}
NEAREST_CHAR = {
    "brute O(n*k)": nearest_char_brute,
    "one pass (original)": nearest_char_original,
    "two pass": nearest_char_two_pass,
}
