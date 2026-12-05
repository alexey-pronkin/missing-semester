"""Проверка ответов из machine-learning/interview-questions.md на numpy."""

import warnings

import numpy as np
import pytest

from ml_checks import (
    average_precision,
    batch_norm,
    conv2d_naive,
    conv2d_param_count,
    conv_out_size,
    cross_entropy,
    expected_calibration_error,
    hit_at_k,
    inverted_dropout,
    layer_norm,
    log_softmax,
    logsumexp,
    ndcg_at_k,
    precision_recall_f1,
    recall_at_k,
    reciprocal_rank,
    roc_auc_pairs,
    roc_auc_trapezoid,
    softmax_naive,
    softmax_stable,
    time_series_splits,
)

RNG = np.random.default_rng(0)


# ---------- Conv2d ----------


def test_conv2d_16_to_32_3x3():
    # Вопрос 1: nn.Conv2d(16, 32, 3) — weight (32, 16, 3, 3) + bias (32,)
    assert 32 * 16 * 3 * 3 == 4608
    assert conv2d_param_count(16, 32, 3, 3) == 4640
    assert conv2d_param_count(16, 32, 3, 3, bias=False) == 4608


@pytest.mark.parametrize(
    "groups, expected",
    [(1, 4640), (4, 32 * 4 * 9 + 32), (16, 32 * 1 * 9 + 32)],  # groups=16=C_in — depthwise (с множителем 2)
)
def test_conv2d_groups_param_count(groups, expected):
    assert conv2d_param_count(16, 32, 3, 3, groups=groups) == expected


@pytest.mark.parametrize(
    "size, k, s, p, d, expected",
    [
        (28, 3, 1, 0, 1, 26),  # valid
        (28, 3, 1, 1, 1, 28),  # same при нечётном k: p = (k-1)/2
        (28, 3, 2, 1, 1, 14),
        (32, 5, 1, 2, 1, 32),
        (28, 3, 2, 2, 2, 14),  # dilation=2: эффективное ядро d(k-1)+1 = 5
        (31, 3, 2, 2, 2, 16),
        (7, 7, 1, 0, 1, 1),
    ],
)
def test_conv_out_size_formula(size, k, s, p, d, expected):
    assert conv_out_size(size, k, s, p, d) == expected


@pytest.mark.parametrize("stride, padding, dilation, groups", [(1, 0, 1, 1), (2, 1, 1, 1), (2, 1, 2, 2), (1, 2, 2, 3), (3, 0, 1, 6)])
def test_naive_conv_shape_matches_formula(stride, padding, dilation, groups):
    x = RNG.normal(size=(2, 6, 11, 9))
    w = RNG.normal(size=(6, 6 // groups, 3, 2))
    b = RNG.normal(size=6)
    y = conv2d_naive(x, w, b, stride, padding, dilation, groups)
    assert y.shape == (
        2,
        6,
        conv_out_size(11, 3, stride, padding, dilation),
        conv_out_size(9, 2, stride, padding, dilation),
    )
    assert w.size + b.size == conv2d_param_count(6, 6, 3, 2, groups=groups)


def test_conv_is_linear_and_bias_is_shift():
    x = RNG.normal(size=(1, 2, 6, 6))
    w = RNG.normal(size=(3, 2, 3, 3))
    b = RNG.normal(size=3)
    y0 = conv2d_naive(x, w)
    np.testing.assert_allclose(conv2d_naive(2 * x, w), 2 * y0)
    np.testing.assert_allclose(conv2d_naive(x, w, b), y0 + b[None, :, None, None])


def test_conv_1x1_is_matmul_over_channels():
    x = RNG.normal(size=(2, 4, 5, 5))
    w = RNG.normal(size=(3, 4, 1, 1))
    expected = np.einsum("oc,nchw->nohw", w[:, :, 0, 0], x)
    np.testing.assert_allclose(conv2d_naive(x, w), expected)


def test_grouped_conv_equals_independent_convs():
    x = RNG.normal(size=(1, 4, 6, 6))
    w = RNG.normal(size=(6, 2, 3, 3))
    y = conv2d_naive(x, w, groups=2)
    y1 = conv2d_naive(x[:, :2], w[:3])
    y2 = conv2d_naive(x[:, 2:], w[3:])
    np.testing.assert_allclose(y, np.concatenate([y1, y2], axis=1))


# ---------- softmax / log-sum-exp ----------


def test_naive_softmax_overflows_stable_does_not():
    z = np.array([1000.0, 1001.0, 1002.0])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        naive = softmax_naive(z)
    assert np.isnan(naive).all()  # inf / inf
    stable = softmax_stable(z)
    np.testing.assert_allclose(stable, softmax_stable(z - 1000))  # инвариантность к сдвигу
    assert np.isclose(stable.sum(), 1.0)


def test_logsumexp_matches_naive_on_small_and_survives_large():
    z = RNG.normal(size=(5, 7))
    np.testing.assert_allclose(logsumexp(z, axis=1), np.log(np.exp(z).sum(axis=1)))
    assert np.isclose(logsumexp(np.array([1000.0, 1000.0])), 1000 + np.log(2))
    assert np.isclose(logsumexp(np.array([-1000.0, -1000.0])), -1000 + np.log(2))


def test_cross_entropy_from_logits():
    logits = RNG.normal(size=(8, 5))
    y = RNG.integers(0, 5, size=8)
    manual = -np.mean(np.log(softmax_stable(logits, axis=1)[np.arange(8), y]))
    assert np.isclose(cross_entropy(logits, y), manual)
    # большие логиты: log(softmax) дал бы log(0) = -inf, log_softmax — конечное число
    big = np.array([[0.0, 2000.0]])
    assert np.isclose(cross_entropy(big, np.array([0])), 2000.0)
    assert np.isfinite(log_softmax(big)).all()


def test_ce_gradient_is_softmax_minus_onehot():
    z = RNG.normal(size=5)
    y = 2
    eps = 1e-6
    num = np.array(
        [(cross_entropy((z + eps * e)[None], np.array([y])) - cross_entropy((z - eps * e)[None], np.array([y]))) / (2 * eps) for e in np.eye(5)]
    )
    np.testing.assert_allclose(num, softmax_stable(z) - np.eye(5)[y], atol=1e-6)


# ---------- нормализации и dropout ----------


def test_batchnorm_vs_layernorm_axes():
    x = RNG.normal(loc=3, scale=2, size=(64, 16))
    bn, ln = batch_norm(x), layer_norm(x)
    np.testing.assert_allclose(bn.mean(axis=0), 0, atol=1e-9)  # по каждому признаку
    np.testing.assert_allclose(bn.std(axis=0), 1, atol=1e-3)
    np.testing.assert_allclose(ln.mean(axis=1), 0, atol=1e-9)  # по каждому примеру
    np.testing.assert_allclose(ln.std(axis=1), 1, atol=1e-3)


def test_layernorm_does_not_depend_on_batch_but_batchnorm_does():
    x = RNG.normal(size=(8, 16))
    np.testing.assert_allclose(layer_norm(x)[:1], layer_norm(x[:1]))
    assert not np.allclose(batch_norm(x)[:2], batch_norm(x[:2]))


def test_inverted_dropout_preserves_expectation_and_is_identity_in_eval():
    x = np.ones(200_000)
    rng = np.random.default_rng(1)
    y = inverted_dropout(x, 0.3, rng, train=True)
    assert abs(y.mean() - 1.0) < 0.01
    assert np.isclose((y == 0).mean(), 0.3, atol=0.01)
    assert set(np.unique(y)) == {0.0, 1 / 0.7}
    np.testing.assert_array_equal(inverted_dropout(x, 0.3, rng, train=False), x)


# ---------- attention ----------


def test_attention_scores_are_n_squared():
    d = 8
    for n in (16, 32):
        q, k = RNG.normal(size=(n, d)), RNG.normal(size=(n, d))
        scores = q @ k.T / np.sqrt(d)
        assert scores.size == n * n  # удвоили n — памяти под scores в 4 раза больше


def test_scaling_by_sqrt_d_keeps_dot_product_variance_near_one():
    d = 512
    q, k = RNG.normal(size=(20_000, d)), RNG.normal(size=(20_000, d))
    dots = (q * k).sum(axis=1)
    assert np.isclose(dots.var(), d, rtol=0.05)
    assert np.isclose((dots / np.sqrt(d)).var(), 1, rtol=0.05)


# ---------- метрики классификации ----------


def test_precision_recall_f1_by_hand():
    y_true = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    y_pred = np.array([1, 1, 1, 0, 1, 1, 0, 0, 0, 0])
    p, r, f1 = precision_recall_f1(y_true, y_pred)  # TP=3 FP=2 FN=1
    assert (p, r) == (3 / 5, 3 / 4)
    assert np.isclose(f1, 2 * 0.6 * 0.75 / 1.35)


def test_accuracy_is_useless_on_imbalance():
    y_true = np.r_[np.ones(10), np.zeros(990)].astype(int)
    y_pred = np.zeros(1000, dtype=int)  # «всегда нет»
    assert (y_true == y_pred).mean() == 0.99
    assert precision_recall_f1(y_true, y_pred) == (0.0, 0.0, 0.0)


def test_roc_auc_pairwise_equals_trapezoid():
    y = RNG.integers(0, 2, size=300)
    s = np.round(RNG.normal(size=300) + y, 1)  # с ничьими
    assert np.isclose(roc_auc_pairs(y, s), roc_auc_trapezoid(y, s))


def test_roc_auc_hides_imbalance_pr_auc_does_not():
    rng = np.random.default_rng(42)
    n_pos, n_neg = 100, 100_000
    y = np.r_[np.ones(n_pos), np.zeros(n_neg)].astype(int)
    s = np.r_[rng.normal(2.0, 1, n_pos), rng.normal(0.0, 1, n_neg)]
    roc = roc_auc_pairs(y, s)
    ap = average_precision(y, s)
    assert roc > 0.9  # выглядит отлично
    assert ap < 0.2  # а среди top-предсказаний в основном ложные срабатывания
    # случайный скор: ROC-AUC ~ 0.5 при любом балансе, AP ~ доля позитивов
    r = rng.random(n_pos + n_neg)
    assert abs(roc_auc_pairs(y, r) - 0.5) < 0.05
    assert average_precision(y, r) < 0.01


def test_calibration_monotone_transform_keeps_auc_changes_ece():
    rng = np.random.default_rng(7)
    p_true = rng.random(20_000)
    y = (rng.random(20_000) < p_true).astype(int)
    overconfident = p_true**3  # монотонно, порядок тот же
    assert np.isclose(roc_auc_pairs(y[:3000], p_true[:3000]), roc_auc_pairs(y[:3000], overconfident[:3000]))
    assert expected_calibration_error(y, p_true) < 0.02
    assert expected_calibration_error(y, overconfident) > 0.1


# ---------- метрики поиска ----------


def test_retrieval_metrics_by_hand():
    ranked = ["d3", "d1", "d7", "d2", "d9"]
    relevant = {"d1", "d2", "d5"}
    assert recall_at_k(ranked, relevant, 2) == 1 / 3
    assert recall_at_k(ranked, relevant, 5) == 2 / 3
    assert hit_at_k(ranked, relevant, 1) == 0.0
    assert hit_at_k(ranked, relevant, 2) == 1.0
    assert reciprocal_rank(ranked, relevant) == 1 / 2
    assert reciprocal_rank(["x"], relevant) == 0.0


def test_ndcg_by_hand():
    gains = {"a": 3, "b": 2, "c": 1}
    assert ndcg_at_k(["a", "b", "c"], gains, 3) == 1.0
    dcg = 0 / np.log2(2) + 3 / np.log2(3) + 2 / np.log2(4)  # ["x", "a", "b"]
    idcg = 3 / np.log2(2) + 2 / np.log2(3) + 1 / np.log2(4)
    assert np.isclose(ndcg_at_k(["x", "a", "b"], gains, 3), dcg / idcg)


# ---------- time series CV ----------


def test_time_series_splits_never_look_into_future():
    for train, test in time_series_splits(100, n_splits=4, gap=3):
        assert train.max() + 3 < test.min()
        assert len(np.intersect1d(train, test)) == 0


# ---------- эмбеддинги (architecture/llms/embeddings.md) ----------


def _normalize(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def test_cosine_equals_dot_for_unit_vectors_and_l2_is_monotone():
    a, b = _normalize(RNG.normal(size=(100, 64))), _normalize(RNG.normal(size=(100, 64)))
    dot = (a * b).sum(axis=1)
    np.testing.assert_allclose(np.linalg.norm(a - b, axis=1) ** 2, 2 - 2 * dot)  # ранжирование по L2 = по косинусу


def test_dot_without_normalization_prefers_long_vectors():
    q = np.array([1.0, 0.0])
    near_short = np.array([0.9, 0.1])
    far_long = np.array([3.0, 3.0])
    assert far_long @ q > near_short @ q  # по dot выигрывает длинный вектор
    assert _normalize(near_short) @ q > _normalize(far_long) @ q  # по косинусу — близкий по направлению


def test_truncated_matryoshka_vector_must_be_renormalized():
    v = _normalize(RNG.normal(size=1024))
    head = v[:256]
    assert np.linalg.norm(head) < 1  # после обрезки норма уже не 1
    assert np.isclose(np.linalg.norm(_normalize(head)), 1)


def test_quantization_memory():
    n, d = 1_000_000, 1024
    float32 = n * d * 4
    int8 = n * d * 1
    binary = np.packbits(np.ones(d, dtype=bool)).nbytes * n
    assert float32 // int8 == 4
    assert float32 // binary == 32
    assert float32 == 4_096_000_000  # 1 млн векторов размерности 1024 во float32 — около 4.1 ГБ
    assert binary == 128_000_000  # в binary — 128 МБ


def test_binary_hamming_tracks_cosine():
    rng = np.random.default_rng(3)
    base = rng.normal(size=256)
    close = base + 0.3 * rng.normal(size=256)
    far = rng.normal(size=256)
    bits = [np.packbits(x > 0) for x in (base, close, far)]
    hamming = [int(np.unpackbits(bits[0] ^ b).sum()) for b in bits[1:]]
    assert hamming[0] < hamming[1]
