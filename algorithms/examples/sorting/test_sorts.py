import random
from dataclasses import dataclass, field

import pytest

import bench
from sorts import SORTS, STABLE


@pytest.mark.parametrize("fn", SORTS.values(), ids=SORTS.keys())
@pytest.mark.parametrize(
    "items",
    [
        [],
        [1],
        [2, 1],
        [1, 2, 3, 4],
        [4, 3, 2, 1],
        [3, 1, 3, 1, 3],
        [0.5, -1, float("inf"), -float("inf")],
        "I N S E R T I O N".split(),  # пример из моего старого insertion_sort.py
    ],
)
def test_examples(fn, items):
    before = list(items)
    assert fn(items) == sorted(items)
    assert items == before  # вход не меняется


@pytest.mark.parametrize("fn", SORTS.values(), ids=SORTS.keys())
def test_property_vs_sorted(fn):
    rng = random.Random(0)
    for _ in range(300):
        items = [rng.randint(-20, 20) for _ in range(rng.randint(0, 40))]
        assert fn(items) == sorted(items)


@dataclass(order=True)
class Rec:
    key: int
    tag: str = field(compare=False)


@pytest.mark.parametrize("name", sorted(STABLE))
def test_stability(name):
    rng = random.Random(1)
    for _ in range(100):
        recs = [Rec(rng.randint(0, 3), str(i)) for i in range(rng.randint(0, 30))]
        got = SORTS[name](recs)
        expected = sorted(recs)  # sorted устойчив по документации
        assert [r.tag for r in got] == [r.tag for r in expected]


def test_heap_sort_is_not_stable():
    # пирамида переставляет равные элементы: найдём контрпример перебором
    rng = random.Random(2)
    for _ in range(100):
        recs = [Rec(rng.randint(0, 1), str(i)) for i in range(10)]
        if [r.tag for r in SORTS["heap (python)"](recs)] != [r.tag for r in sorted(recs)]:
            return
    pytest.fail("ожидали неустойчивость heap sort")


def test_bench_smoke():
    assert "reversed" in bench.main(["--quick"])
