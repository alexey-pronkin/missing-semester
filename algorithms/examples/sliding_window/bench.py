"""Бенчмарк решений задач на серии и скользящее окно.

    python bench.py           # n до 10^6, несколько секунд
    python bench.py --quick   # крошечные размеры, для smoke-теста

Вход: случайные 0/1, единица с вероятностью 0.9 (длинные серии, нули редки).
Время — лучшее из repeat прогонов (time.perf_counter), в миллисекундах.
"""

from __future__ import annotations

import argparse
import random
import time
from collections.abc import Callable, Sequence

from runs import LONGEST_AFTER_DELETE, MAX_ONES, MAX_POWER


def best_ms(fn: Callable[[], object], repeat: int) -> float:
    best = float("inf")
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best * 1000


def table(title: str, sizes: Sequence[int], rows: dict[str, list[float | None]]) -> str:
    head = f"| {title} | " + " | ".join(f"n={n:,}".replace(",", "_") for n in sizes) + " |"
    sep = "|---|" + "---:|" * len(sizes)
    body = [
        f"| {name} | " + " | ".join("—" if t is None else f"{t:.3f}" for t in times) + " |"
        for name, times in rows.items()
    ]
    return "\n".join([head, sep, *body])


def run(funcs: dict[str, Callable], sizes: Sequence[int], data: dict[int, object],
        limits: dict[str, int], repeat: int) -> dict[str, list[float | None]]:
    rows: dict[str, list[float | None]] = {name: [] for name in funcs}
    for n in sizes:
        for name, fn in funcs.items():
            if n > limits.get(name, n):
                rows[name].append(None)
                continue
            rows[name].append(best_ms(lambda: fn(data[n]), repeat))
    return rows


def main(argv: Sequence[str] | None = None) -> str:
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    args = p.parse_args(argv)
    rng = random.Random(42)

    sizes, repeat = ([10, 100], 1) if args.quick else ([1_000, 10_000, 100_000, 1_000_000], 3)
    bits = {n: [int(rng.random() < 0.9) for _ in range(n)] for n in sizes}
    text = {n: "".join(rng.choice("aab") for _ in range(n)) for n in sizes}
    limits = {"brute O(n^2)": 1_000}

    report = "\n".join([
        "LeetCode 1446, строка из 'a'/'b' (мс)",
        table("max_power", sizes, run(MAX_POWER, sizes, text, {}, repeat)),
        "",
        "LeetCode 485 (мс)",
        table("max_ones", sizes, run(MAX_ONES, sizes, bits, {}, repeat)),
        "",
        "LeetCode 1493 (мс)",
        table("after_delete", sizes, run(LONGEST_AFTER_DELETE, sizes, bits, limits, repeat)),
    ])
    print(report)
    return report


if __name__ == "__main__":
    main()
