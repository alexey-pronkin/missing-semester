import random

import pytest

import bench
from n_sum import FOUR_SUM, THREE_SUM, TWO_SUM, canon, two_sum_sorted

# ---------------------------------------------------------------- 2Sum


def check_pair(nums, target, ans):
    i, j = ans
    assert 0 <= i < j < len(nums)
    assert nums[i] + nums[j] == target


@pytest.mark.parametrize("fn", TWO_SUM.values(), ids=TWO_SUM.keys())
@pytest.mark.parametrize(
    "nums, target",
    [
        ([2, 7, 11, 15], 9),  # пример с LeetCode
        ([3, 2, 4], 6),  # нельзя брать 3 дважды
        ([3, 3], 6),  # одинаковые значения на разных индексах
        ([-3, 4, 3, 90], 0),
        ([0, 4, 3, 0], 0),
    ],
)
def test_two_sum_examples(fn, nums, target):
    check_pair(nums, target, fn(nums, target))


@pytest.mark.parametrize("fn", TWO_SUM.values(), ids=TWO_SUM.keys())
@pytest.mark.parametrize("nums, target", [([], 0), ([5], 10), ([1, 2], 4), ([3], 6)])
def test_two_sum_no_answer(fn, nums, target):
    assert fn(nums, target) is None


def test_two_sum_sorted():
    assert two_sum_sorted([2, 7, 11, 15], 9) == (0, 1)
    assert two_sum_sorted([-1, 0], -1) == (0, 1)
    assert two_sum_sorted([1, 2, 3], 7) is None


@pytest.mark.parametrize("fn", TWO_SUM.values(), ids=TWO_SUM.keys())
def test_two_sum_property(fn):
    rng = random.Random(1)
    brute = TWO_SUM["brute O(n^2)"]
    for _ in range(300):
        nums = [rng.randint(-10, 10) for _ in range(rng.randint(0, 12))]
        target = rng.randint(-20, 20)
        ans = fn(nums, target)
        if brute(nums, target) is None:
            assert ans is None
        else:
            check_pair(nums, target, ans)
        assert two_sum_sorted(sorted(nums), target) is None or ans is not None


# ---------------------------------------------------------------- 3Sum / 4Sum


@pytest.mark.parametrize("fn", THREE_SUM.values(), ids=THREE_SUM.keys())
def test_three_sum_examples(fn):
    assert canon(fn([-1, 0, 1, 2, -1, -4])) == [(-1, -1, 2), (-1, 0, 1)]
    assert canon(fn([0, 0, 0, 0])) == [(0, 0, 0)]
    assert canon(fn([0, 1, 1])) == []
    assert canon(fn([])) == []
    assert canon(fn([1, 2, 3], 6)) == [(1, 2, 3)]


@pytest.mark.parametrize("fn", FOUR_SUM.values(), ids=FOUR_SUM.keys())
def test_four_sum_examples(fn):
    assert canon(fn([1, 0, -1, 0, -2, 2], 0)) == [(-2, -1, 1, 2), (-2, 0, 0, 2), (-1, 0, 0, 1)]
    assert canon(fn([2, 2, 2, 2, 2], 8)) == [(2, 2, 2, 2)]
    assert canon(fn([1, 2, 3], 6)) == []
    assert canon(fn([], 0)) == []
    # большие числа: в Python переполнения нет, на C++/Java здесь нужен long
    big = 10**9
    assert canon(fn([big, big, big, big], 4 * big)) == [(big,) * 4]


@pytest.mark.parametrize("fn", FOUR_SUM.values(), ids=FOUR_SUM.keys())
def test_four_sum_does_not_mutate_input(fn):
    nums = [3, 1, 2, 0, -1]
    fn(nums, 3)
    assert nums == [3, 1, 2, 0, -1]


@pytest.mark.parametrize(
    "family, k", [(THREE_SUM, 3), (FOUR_SUM, 4)], ids=["3sum", "4sum"]
)
def test_property_vs_brute_force(family, k):
    rng = random.Random(k)
    brute = next(iter(family.values()))
    for _ in range(200):
        nums = [rng.randint(-6, 6) for _ in range(rng.randint(0, 11))]
        target = rng.randint(-5, 5)
        expected = canon(brute(nums, target))
        for name, fn in family.items():
            got = fn(nums, target)
            assert canon(got) == expected, (name, nums, target)
            assert len(got) == len(set(map(tuple, map(sorted, got)))), f"{name}: дубликаты"


def test_bench_smoke():
    report = bench.main(["--quick"])
    assert "2Sum" in report and "4Sum" in report
