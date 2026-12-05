"""Бенчмарк сортировок на разных типах входа.

    python bench.py           # около 10 секунд на Apple M4
    python bench.py --quick   # крошечные размеры, для smoke-теста

Время — лучшее из repeat прогонов (time.perf_counter), в миллисекундах.
"""

from __future__ import annotations

import argparse
import random
import time
from collections.abc import Callable, Sequence

from sorts import SORTS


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


def inputs(n: int, rng: random.Random) -> dict[str, list[int]]:
    rand = [rng.randrange(n * 10) for _ in range(n)]
    nearly = sorted(rand)
    for _ in range(max(1, n // 100)):  # 1% случайных перестановок пар
        i, j = rng.randrange(n), rng.randrange(n)
        nearly[i], nearly[j] = nearly[j], nearly[i]
    return {
        "random": rand,
        "sorted": sorted(rand),
        "nearly sorted (1% swaps)": nearly,
        "reversed": sorted(rand, reverse=True),
        "few unique (0..9)": [rng.randrange(10) for _ in range(n)],
    }


def limit(name: str, kind: str, quadratic_limit: int) -> int:
    """Максимальный n для квадратичных алгоритмов, чтобы бенчмарк шёл секунды, а не минуты."""
    if name == "insertion":
        # время O(n + число инверсий): на sorted линейно, на почти отсортированном терпимо
        return {"sorted": 10**9, "nearly sorted (1% swaps)": quadratic_limit}.get(kind, quadratic_limit // 10)
    if name == "binary insertion":
        return quadratic_limit * 10  # сравнений O(n log n), но сдвигов O(n^2) (memmove)
    return 10**9


def main(argv: Sequence[str] | None = None) -> str:
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    args = p.parse_args(argv)
    rng = random.Random(42)

    if args.quick:
        sizes, repeat, quadratic_limit = [10, 50], 1, 50
    else:
        sizes, repeat, quadratic_limit = [100, 1_000, 10_000, 100_000], 3, 10_000

    data = {n: inputs(n, rng) for n in sizes}
    parts = []
    for kind in data[sizes[0]]:
        rows: dict[str, list[float | None]] = {name: [] for name in SORTS}
        for n in sizes:
            for name, fn in SORTS.items():
                if n > limit(name, kind, quadratic_limit):
                    rows[name].append(None)
                    continue
                rows[name].append(best_ms(lambda: fn(data[n][kind]), repeat))
        parts.append(f"{kind} (мс)\n" + table(kind, sizes, rows))
    report = "\n\n".join(parts)
    print(report)
    return report


if __name__ == "__main__":
    main()
