# ml_checks

Проверяю ответы из [interview-questions.md](../../interview-questions.md) на numpy: формулы Conv2d против наивной свёртки,
устойчивый softmax и log-sum-exp, BatchNorm vs LayerNorm, inverted dropout, метрики классификации
(ROC-AUC двумя способами, PR-AUC на дисбалансе, калибровка) и метрики поиска (Recall@k, MRR, nDCG), а также свойства эмбеддингов: косинус vs dot, обрезка Matryoshka, память int8 и binary.

Метрики поиска и свойства эмбеддингов относятся к заметкам [метрики](../../../architecture/llms/metrics.md)
и [эмбеддинги](../../../architecture/llms/embeddings.md).

Наивную свёртку из `ml_checks.py` я один раз сверил с `torch.nn.Conv2d` (torch 2.15.0, stride, padding,
dilation и groups одновременно): расхождение около 2e-16. Тесты от torch не зависят.

```bash
uv run --no-project --with numpy --with pytest pytest -q -p no:cacheprovider
```
