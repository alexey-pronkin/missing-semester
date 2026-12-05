"""Эталонные реализации на чистом numpy для проверки формул из interview-questions.md.

Код намеренно наивный (циклы вместо векторизации): его задача — быть очевидно правильным.
"""

from __future__ import annotations

import numpy as np

# ---------- Conv2d ----------


def conv_out_size(size: int, kernel: int, stride: int = 1, padding: int = 0, dilation: int = 1) -> int:
    """Размер выхода свёртки по одной оси (формула из документации torch.nn.Conv2d)."""
    return (size + 2 * padding - dilation * (kernel - 1) - 1) // stride + 1


def conv2d_param_count(c_in: int, c_out: int, kh: int, kw: int, groups: int = 1, bias: bool = True) -> int:
    assert c_in % groups == 0 and c_out % groups == 0
    return c_out * (c_in // groups) * kh * kw + (c_out if bias else 0)


def conv2d_naive(
    x: np.ndarray,
    w: np.ndarray,
    b: np.ndarray | None = None,
    stride: int = 1,
    padding: int = 0,
    dilation: int = 1,
    groups: int = 1,
) -> np.ndarray:
    """Кросс-корреляция как в torch: x — (N, C_in, H, W), w — (C_out, C_in/groups, kH, kW)."""
    n, c_in, h, wd = x.shape
    c_out, c_in_g, kh, kw = w.shape
    assert c_in_g * groups == c_in
    xp = np.pad(x, ((0, 0), (0, 0), (padding, padding), (padding, padding)))
    h_out = conv_out_size(h, kh, stride, padding, dilation)
    w_out = conv_out_size(wd, kw, stride, padding, dilation)
    out = np.zeros((n, c_out, h_out, w_out))
    c_out_g = c_out // groups
    for o in range(c_out):
        g = o // c_out_g  # группа выходного канала
        for i in range(h_out):
            for j in range(w_out):
                acc = 0.0
                for c in range(c_in_g):
                    for p in range(kh):
                        for q in range(kw):
                            acc = acc + w[o, c, p, q] * xp[:, g * c_in_g + c, i * stride + p * dilation, j * stride + q * dilation]
                out[:, o, i, j] = acc
        if b is not None:
            out[:, o] += b[o]
    return out


# ---------- softmax / cross-entropy ----------


def logsumexp(z: np.ndarray, axis: int = -1) -> np.ndarray:
    m = np.max(z, axis=axis, keepdims=True)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(z - m), axis=axis))


def softmax_naive(z: np.ndarray, axis: int = -1) -> np.ndarray:
    e = np.exp(z)
    return e / e.sum(axis=axis, keepdims=True)


def softmax_stable(z: np.ndarray, axis: int = -1) -> np.ndarray:
    e = np.exp(z - z.max(axis=axis, keepdims=True))
    return e / e.sum(axis=axis, keepdims=True)


def log_softmax(z: np.ndarray, axis: int = -1) -> np.ndarray:
    return z - np.expand_dims(logsumexp(z, axis=axis), axis)


def cross_entropy(logits: np.ndarray, target: np.ndarray) -> float:
    """Средняя CE по батчу из логитов: -log_softmax(z)[y]."""
    ls = log_softmax(logits, axis=1)
    return float(-ls[np.arange(len(target)), target].mean())


# ---------- нормализации ----------


def batch_norm(x: np.ndarray, eps: float = 1e-5) -> np.ndarray:
    """x — (N, D): статистики по батчу, для каждого признака отдельно (без affine)."""
    mu, var = x.mean(axis=0), x.var(axis=0)
    return (x - mu) / np.sqrt(var + eps)


def layer_norm(x: np.ndarray, eps: float = 1e-5) -> np.ndarray:
    """x — (N, D): статистики по признакам, для каждого примера отдельно (без affine)."""
    mu, var = x.mean(axis=1, keepdims=True), x.var(axis=1, keepdims=True)
    return (x - mu) / np.sqrt(var + eps)


def inverted_dropout(x: np.ndarray, p: float, rng: np.random.Generator, train: bool) -> np.ndarray:
    if not train or p == 0:
        return x
    mask = rng.random(x.shape) >= p
    return x * mask / (1 - p)


# ---------- метрики классификации ----------


def confusion(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[int, int, int, int]:
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    return tp, fp, fn, tn


def precision_recall_f1(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float, float]:
    tp, fp, fn, _ = confusion(y_true, y_pred)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f1


def roc_auc_pairs(y_true: np.ndarray, score: np.ndarray) -> float:
    """ROC-AUC как вероятность, что случайный позитив получил score выше случайного негатива (ничья = 1/2)."""
    pos, neg = score[y_true == 1], score[y_true == 0]
    diff = pos[:, None] - neg[None, :]
    return float(((diff > 0) + 0.5 * (diff == 0)).mean())


def roc_auc_trapezoid(y_true: np.ndarray, score: np.ndarray) -> float:
    """ROC-AUC как площадь под ROC-кривой (перебор порогов + трапеции)."""
    thresholds = np.r_[np.inf, np.unique(score)[::-1]]
    p, n = (y_true == 1).sum(), (y_true == 0).sum()
    tpr = np.array([((score >= t) & (y_true == 1)).sum() / p for t in thresholds])
    fpr = np.array([((score >= t) & (y_true == 0)).sum() / n for t in thresholds])
    return float(np.sum(np.diff(fpr) * (tpr[1:] + tpr[:-1]) / 2))


def average_precision(y_true: np.ndarray, score: np.ndarray) -> float:
    """PR-AUC в варианте average precision: сумма (R_k - R_{k-1}) * P_k по порогам."""
    order = np.argsort(-score, kind="stable")
    y = y_true[order]
    tp = np.cumsum(y)
    precision = tp / np.arange(1, len(y) + 1)
    return float((precision * y).sum() / y.sum())


def expected_calibration_error(y_true: np.ndarray, prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.minimum((prob * n_bins).astype(int), n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            ece += m.mean() * abs(y_true[m].mean() - prob[m].mean())
    return float(ece)


# ---------- метрики поиска ----------


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant)


def hit_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return float(any(d in relevant for d in ranked[:k]))


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    for i, d in enumerate(ranked, start=1):
        if d in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[str], gains: dict[str, float], k: int) -> float:
    """nDCG@k с gain = rel (линейный вариант): DCG = sum rel_i / log2(i + 1)."""

    def dcg(rels: list[float]) -> float:
        return sum(r / np.log2(i + 1) for i, r in enumerate(rels, start=1))

    actual = dcg([gains.get(d, 0.0) for d in ranked[:k]])
    ideal = dcg(sorted(gains.values(), reverse=True)[:k])
    return actual / ideal if ideal else 0.0


# ---------- time series CV ----------


def time_series_splits(n: int, n_splits: int, gap: int = 0) -> list[tuple[np.ndarray, np.ndarray]]:
    """Expanding window: train всегда строго раньше test, между ними можно оставить gap."""
    fold = n // (n_splits + 1)
    out = []
    for i in range(1, n_splits + 1):
        train_end = i * fold
        test_start = train_end + gap
        out.append((np.arange(0, train_end), np.arange(test_start, min(test_start + fold, n))))
    return out
