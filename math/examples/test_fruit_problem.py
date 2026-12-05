from fractions import Fraction as F

from fruit_problem import add, cubic, from_fruits, lhs, main, on_curve, to_fruits


def test_cubic_coefficient_is_7():
    # (-1, 4, 11) — решение; с коэффициентом 5abc равенство бы не выполнялось
    a, b, c = -1, 4, 11
    s, p, q = a + b + c, a * b + b * c + c * a, a * b * c
    assert cubic(a, b, c) == 0
    assert s**3 - 6 * s * p + 5 * q != 0
    assert lhs(a, b, c) == 4


def test_start_point_and_doubling():
    P = from_fruits(4, -1, 11)
    assert P == (F(-100), F(260)) and on_curve(P)
    assert to_fruits(P) == [4, -1, 11]
    assert add(P, P) == (F(8836, 25), F(-950716, 125))


def test_positive_solution_at_9P():
    n, (a, b, c) = main()
    assert n == 9
    assert min(a, b, c) > 0
    assert lhs(a, b, c) == 4
    assert [len(str(v)) for v in (a, b, c)] == [81, 80, 79]
