"""Бенчмарк расстояний на строках.

    python bench.py           # несколько секунд
    python bench.py --quick   # крошечные размеры, для smoke-теста

Время — лучшее из repeat прогонов (time.perf_counter), в миллисекундах.
"""

from __future__ import annotations

import argparse
import random
import time
from collections.abc import Callable, Sequence

from distance import HAMMING, LEVENSHTEIN, NEAREST_CHAR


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


def run(funcs: dict[str, Callable], sizes: Sequence[int], data: dict[int, tuple],
        limits: dict[str, int], repeat: int) -> dict[str, list[float | None]]:
    rows: dict[str, list[float | None]] = {name: [] for name in funcs}
    for n in sizes:
        for name, fn in funcs.items():
            if n > limits.get(name, n):
                rows[name].append(None)
                continue
            rows[name].append(best_ms(lambda: fn(*data[n]), repeat))
    return rows


def main(argv: Sequence[str] | None = None) -> str:
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    args = p.parse_args(argv)
    rng = random.Random(42)

    def word(n: int, alphabet: str = "acgt") -> str:
        return "".join(rng.choice(alphabet) for _ in range(n))

    if args.quick:
        h_sizes, l_sizes, c_sizes, repeat = [10], [5, 10], [10], 1
    else:
        h_sizes, l_sizes, c_sizes, repeat = [1_000, 1_000_000], [100, 300, 1_000], [1_000, 100_000], 3

    h_data = {n: (word(n), word(n)) for n in h_sizes}
    l_data = {n: (word(n), word(n)) for n in l_sizes}
    # c встречается редко (1 из 50), поэтому перебор по всем вхождениям заметно дороже
    c_data = {n: (word(n, "abcdefghijklmnopqrstuvwxy" * 2 + "z"), "z") for n in c_sizes}
    for n, (s, c) in c_data.items():
        if c not in s:
            c_data[n] = (s + c, c)

    report = "\n".join([
        "Хэмминг, строки из ACGT (мс)",
        table("hamming", h_sizes, run(HAMMING, h_sizes, h_data, {}, repeat)),
        "",
        "Левенштейн, две случайные строки длины n из ACGT (мс)",
        table("levenshtein", l_sizes,
              run(LEVENSHTEIN, l_sizes, l_data, {"memo (top-down)": 300}, repeat)),
        "",
        "LeetCode 821, символ встречается ~1 раз на 50 (мс)",
        table("nearest char", c_sizes,
              run(NEAREST_CHAR, c_sizes, c_data, {"brute O(n*k)": 1_000}, repeat)),
    ])
    print(report)
    return report


if __name__ == "__main__":
    main()
