"""Задача про фрукты: a/(b+c) + b/(a+c) + c/(a+b) = 4 в положительных целых.

Точная рациональная арифметика (fractions), без внешних библиотек:
1) проверяем раскрытие скобок (коэффициент 7abc, не 5abc);
2) ищем маленькие целые решения перебором;
3) переходим на эллиптическую кривую y^2 = x^3 + 109x^2 + 224x;
4) складываем точку P = (-100, 260) саму с собой, пока (a, b, c) не станут > 0.

Run: python3 fruit_problem.py
"""

from fractions import Fraction as F
from itertools import product
from math import gcd, lcm

A2, A4 = 109, 224  # y^2 = x^3 + A2*x^2 + A4*x


def lhs(a, b, c):
    return F(a, b + c) + F(b, a + c) + F(c, a + b)


def cubic(a, b, c):
    """Уравнение без дробей: s^3 - 6sp + 7q = 0."""
    s, p, q = a + b + c, a * b + b * c + c * a, a * b * c
    return s**3 - 6 * s * p + 7 * q


def on_curve(P):
    x, y = P
    return y * y == x**3 + A2 * x * x + A4 * x


def add(P, Q):
    """Сложение точек (без точки на бесконечности — для нашего пути её не встретится)."""
    (x1, y1), (x2, y2) = P, Q
    if P == Q:
        m = (3 * x1 * x1 + 2 * A2 * x1 + A4) / (2 * y1)  # касательная
    else:
        m = (y2 - y1) / (x2 - x1)  # секущая
    x3 = m * m - A2 - x1 - x2
    y3 = m * (x1 - x3) - y1
    return x3, y3


def to_fruits(P):
    x, y = P
    vals = [56 - x + y, 56 - x - y, -56 - 12 * x]
    d = lcm(*(v.denominator for v in vals))
    ints = [int(v * d) for v in vals]
    g = gcd(*ints)
    return [v // g for v in ints]


def from_fruits(a, b, c):
    u, v, w = a + b, a - b, c
    return F(-28 * (u + 2 * w), 6 * u - w), F(364 * v, 6 * u - w)


def main():
    # 1. Проверка алгебры на случайных точках: cubic == 0  <=>  lhs == 4
    for a, b, c in [(-1, 4, 11), (2, 3, 5), (7, -2, 9)]:
        assert (cubic(a, b, c) == 0) == (lhs(a, b, c) == 4)

    # 2. Перебор маленьких целых
    small = sorted(
        {
            tuple(sorted(t))
            for t in product(range(-20, 21), repeat=3)
            if (t[0] + t[1]) * (t[0] + t[2]) * (t[1] + t[2]) != 0 and cubic(*t) == 0
            and gcd(*t) == 1
        }
    )
    print("маленькие примитивные решения:", small[:6], "...")
    assert lhs(-1, 4, 11) == 4

    # 3. Начальная точка
    P = from_fruits(4, -1, 11)
    assert P == (F(-100), F(260)) and on_curve(P)
    assert to_fruits(P) == [4, -1, 11]

    # 4. nP до положительного решения
    Q = P
    for n in range(1, 20):
        a, b, c = to_fruits(Q)
        signs = "".join("+" if v > 0 else "-" for v in (a, b, c))
        print(f"{n}P: x≈{float(Q[0]):>10.3f}  знаки {signs}")
        if min(a, b, c) > 0:
            break
        Q = add(Q, P)
        assert on_curve(Q)

    assert lhs(a, b, c) == 4
    for name, v in (("a (🍎)", a), ("b (🍌)", b), ("c (🍍)", c)):
        print(f"{name}: {len(str(v))} цифр\n  {v}")
    return n, (a, b, c)


if __name__ == "__main__":
    main()
