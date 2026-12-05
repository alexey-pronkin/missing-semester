"""Бенчмарк подходов к 2Sum / 3Sum / 4Sum.

    python bench.py           # полные размеры, несколько секунд
    python bench.py --quick   # крошечные размеры, для smoke-теста

Время — лучшее из repeat прогонов (time.perf_counter), в миллисекундах.
Худший случай: решения нет, поэтому каждый алгоритм проходит весь перебор.
"""

from __future__ import annotations

import argparse
import random
import time
from collections.abc import Callable, Sequence

from n_sum import FOUR_SUM, THREE_SUM, TWO_SUM, two_sum_sorted


def best_ms(fn: Callable[[], object], repeat: int) -> float:
    best = float("inf")
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best * 1000


def table(title: str, sizes: Sequence[int], rows: dict[str, list[float | None]]) -> str:
    head = f"| {title} | " + " | ".join(f"n={n}" for n in sizes) + " |"
    sep = "|---|" + "---:|" * len(sizes)
    body = [
        f"| {name} | " + " | ".join("—" if t is None else f"{t:.3f}" for t in times) + " |"
        for name, times in rows.items()
    ]
    return "\n".join([head, sep, *body])


def run(funcs: dict[str, Callable], sizes: Sequence[int], limits: dict[str, int],
        make: Callable[[int], tuple[list[int], int]], repeat: int) -> dict[str, list[float | None]]:
    rows: dict[str, list[float | None]] = {name: [] for name in funcs}
    for n in sizes:
        nums, target = make(n)
        for name, fn in funcs.items():
            if n > limits.get(name, n):
                rows[name].append(None)  # слишком долго, пропускаем
                continue
            rows[name].append(best_ms(lambda: fn(nums, target), repeat))
    return rows


def main(argv: Sequence[str] | None = None) -> str:
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    args = p.parse_args(argv)
    rng = random.Random(42)

    def no_pair(n: int) -> tuple[list[int], int]:
        # неотрицательные числа и отрицательный target: решения точно нет
        return [rng.randrange(10 * n) for _ in range(n)], -1

    def mixed(n: int) -> tuple[list[int], int]:
        # числа в узком диапазоне, много решений и повторов (как в тестах LeetCode)
        return [rng.randint(-n // 4 - 1, n // 4 + 1) for _ in range(n)], 0

    if args.quick:
        s2, s3, s4, repeat = [10, 20], [10, 20], [8, 12], 1
        lim2, lim3, lim4 = {}, {}, {}
    else:
        s2, s3, s4, repeat = [100, 1_000, 10_000, 100_000], [50, 200, 1_000], [30, 60, 120], 3
        lim2 = {"brute O(n^2)": 10_000}
        lim3 = {"brute O(n^3)": 200}
        lim4 = {"brute O(n^4)": 60, "capped brute": 60, "Counter dedupe": 60}

    def no_pair_sorted(n: int) -> tuple[list[int], int]:
        nums, target = no_pair(n)
        return sorted(nums), target

    rows2 = run(TWO_SUM, s2, lim2, no_pair, repeat)
    rows2 |= run({"2ptr, вход уже отсортирован O(n)": two_sum_sorted}, s2, {}, no_pair_sorted, repeat)

    out = [
        "2Sum, решения нет (мс)",
        table("2Sum", s2, rows2),
        "",
        "3Sum, числа в [-n/4, n/4], target = 0 (мс)",
        table("3Sum", s3, run(THREE_SUM, s3, lim3, mixed, repeat)),
        "",
        "4Sum, числа в [-n/4, n/4], target = 0 (мс)",
        table("4Sum", s4, run(FOUR_SUM, s4, lim4, mixed, repeat)),
    ]
    report = "\n".join(out)
    print(report)
    return report


if __name__ == "__main__":
    main()
