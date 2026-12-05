import itertools
import random

import pytest

import bench
from distance import (
    HAMMING,
    LEVENSHTEIN,
    NEAREST_CHAR,
    hamming_bits,
    levenshtein_brute,
    levenshtein_memo,
)


@pytest.mark.parametrize("fn", HAMMING.values(), ids=HAMMING.keys())
def test_hamming(fn):
    assert fn("karolin", "kathrin") == 3
    assert fn("1011101", "1001001") == 2
    assert fn("", "") == 0
    assert fn("abc", "abc") == 0
    with pytest.raises(ValueError):
        fn("abc", "ab")


def test_hamming_bits():
    assert hamming_bits(1, 4) == 2  # пример с LeetCode: 001 vs 100
    assert hamming_bits(3, 1) == 1
    assert hamming_bits(0, 0) == 0
    assert hamming_bits(2**64 - 1, 0) == 64  # big int, не только 32 бита
    with pytest.raises(ValueError):
        hamming_bits(-1, 0)


def test_hamming_bits_matches_string_version():
    rng = random.Random(0)
    for _ in range(200):
        x, y = rng.getrandbits(40), rng.getrandbits(40)
        assert hamming_bits(x, y) == HAMMING["zip+genexpr"](f"{x:040b}", f"{y:040b}")


@pytest.mark.parametrize("fn", [levenshtein_brute, *LEVENSHTEIN.values()])
@pytest.mark.parametrize(
    "a, b, expected",
    [
        ("horse", "ros", 3),  # примеры с LeetCode 72
        ("intention", "execution", 5),
        ("kitten", "sitting", 3),
        ("", "", 0),
        ("", "abc", 3),
        ("abc", "", 3),
        ("abc", "abc", 0),
        ("ab", "ba", 2),  # перестановки нет, это не Дамерау-Левенштейн
    ],
)
def test_levenshtein_examples(fn, a, b, expected):
    assert fn(a, b) == expected


def test_levenshtein_properties():
    rng = random.Random(1)
    words = ["".join(rng.choice("ab") for _ in range(rng.randint(0, 6))) for _ in range(25)]
    for a, b in itertools.product(words, repeat=2):
        d = levenshtein_brute(a, b)
        for name, fn in LEVENSHTEIN.items():
            assert fn(a, b) == d, (name, a, b)
        # метрика: симметрия, ноль только на равных, нижняя и верхняя оценки
        assert d == LEVENSHTEIN["two rows"](b, a)
        assert (d == 0) == (a == b)
        assert abs(len(a) - len(b)) <= d <= max(len(a), len(b))
        if len(a) == len(b):
            assert d <= HAMMING["zip+genexpr"](a, b)
    for a, b, c in itertools.islice(itertools.product(words, repeat=3), 2000):
        f = LEVENSHTEIN["two rows"]
        assert f(a, c) <= f(a, b) + f(b, c)  # неравенство треугольника


def test_levenshtein_memo_recursion_limit():
    # сверху вниз глубина рекурсии ~ n + m: на длинных строках падает
    with pytest.raises(RecursionError):
        levenshtein_memo("a" * 3000, "b" * 3000)
    assert LEVENSHTEIN["two rows"]("a" * 3000, "b" * 3000) == 3000


@pytest.mark.parametrize("fn", NEAREST_CHAR.values(), ids=NEAREST_CHAR.keys())
@pytest.mark.parametrize(
    "s, c, expected",
    [
        ("j", "j", [0]),
        ("sgtjtyjdgj", "j", [3, 2, 1, 0, 1, 1, 0, 1, 1, 0]),  # из старого файла
        ("loveleetcode", "e", [3, 2, 1, 0, 1, 0, 0, 1, 2, 2, 1, 0]),  # LeetCode
        ("aaab", "b", [3, 2, 1, 0]),
        ("baaa", "b", [0, 1, 2, 3]),
        ("baab", "b", [0, 1, 1, 0]),  # середина между вхождениями не целая
        ("babab", "b", [0, 1, 0, 1, 0]),  # середина ровно на i
    ],
)
def test_nearest_char(fn, s, c, expected):
    assert fn(s, c) == expected


@pytest.mark.parametrize("fn", NEAREST_CHAR.values(), ids=NEAREST_CHAR.keys())
def test_nearest_char_missing(fn):
    with pytest.raises(ValueError):
        fn("abc", "z")


def test_nearest_char_property():
    rng = random.Random(2)
    for _ in range(2000):
        s = "".join(rng.choice("xy") for _ in range(rng.randint(1, 20)))
        if "x" not in s:
            s += "x"
        expected = NEAREST_CHAR["brute O(n*k)"](s, "x")
        for name, fn in NEAREST_CHAR.items():
            assert fn(s, "x") == expected, (name, s)


def test_bench_smoke():
    assert "Левенштейн" in bench.main(["--quick"])
