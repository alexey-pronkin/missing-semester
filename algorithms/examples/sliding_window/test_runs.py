import random

import pytest

import bench
from runs import LONGEST_AFTER_DELETE, MAX_ONES, MAX_POWER


@pytest.mark.parametrize("fn", MAX_POWER.values(), ids=MAX_POWER.keys())
@pytest.mark.parametrize(
    "s, expected",
    [("leetcode", 2), ("abbcccddddeeeeedcba", 5), ("j", 1), ("", 0), ("aaaa", 4), ("abab", 1)],
)
def test_max_power(fn, s, expected):
    assert fn(s) == expected


@pytest.mark.parametrize("fn", MAX_ONES.values(), ids=MAX_ONES.keys())
@pytest.mark.parametrize(
    "nums, expected",
    [([1, 1, 0, 1, 1, 1], 3), ([1, 0, 1, 1, 0, 1], 2), ([], 0), ([0, 0], 0), ([1], 1)],
)
def test_max_ones(fn, nums, expected):
    assert fn(nums) == expected


@pytest.mark.parametrize("fn", LONGEST_AFTER_DELETE.values(), ids=LONGEST_AFTER_DELETE.keys())
@pytest.mark.parametrize(
    "nums, expected",
    [
        # примеры с LeetCode
        ([1, 1, 0, 1], 3),
        ([0, 1, 1, 1, 0, 1, 1, 0, 1], 5),
        ([1, 1, 1], 2),  # нулей нет: удалить обязаны единицу
        # мои старые assert-ы из longest-subarray-...py
        ([1, 1, 0, 0, 1], 2),
        ([1, 0, 1, 0, 1, 1], 3),
        ([0, 1], 1),
        ([1, 1], 1),
        ([0, 0, 0], 0),
        # края
        ([], 0),
        ([1], 0),
        ([0], 0),
    ],
)
def test_longest_after_delete(fn, nums, expected):
    assert fn(nums) == expected


def test_property_vs_brute_force():
    rng = random.Random(0)
    brute = LONGEST_AFTER_DELETE["brute O(n^2)"]
    for _ in range(1000):
        p = rng.random()
        nums = [int(rng.random() < p) for _ in range(rng.randint(0, 25))]
        expected_ones = max(
            (len(r) for r in "".join(map(str, nums)).split("0")), default=0
        )
        for name, fn in MAX_ONES.items():
            assert fn(nums) == expected_ones, (name, nums)
        expected = brute(nums)
        for name, fn in LONGEST_AFTER_DELETE.items():
            assert fn(nums) == expected, (name, nums)
        s = "".join(rng.choice("ab") for _ in range(len(nums)))
        assert MAX_POWER["loop"](s) == MAX_POWER["groupby"](s)


def test_bench_smoke():
    assert "1493" in bench.main(["--quick"])
