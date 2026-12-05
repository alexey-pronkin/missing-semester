# Machine Learning

Заметки по классическому ML и глубокому обучению. Про эмбеддинги, метрики LLM и RAG — в [architecture/llms](../architecture/llms/README.md).

| Заметка | О чём |
|---|---|
| [Вопросы с собеседований](interview-questions.md) | параметры и размер выхода Conv2d, bias-variance, L1/L2, BatchNorm vs LayerNorm, dropout, устойчивый softmax, Adam vs SGD, residual-связи, $O(n^2)$ в attention, метрики на дисбалансе, калибровка, утечки, CV для временных рядов, бустинг vs лес |

## Примеры

| Пример | Что проверяет |
|---|---|
| [ml_checks](examples/ml_checks/README.md) | формулы из вопросов: наивная свёртка на numpy, log-sum-exp, нормализации, ROC-AUC/PR-AUC, ECE, Recall@k, MRR, nDCG |

```bash
cd machine-learning/examples/ml_checks && uv run --no-project --with numpy --with pytest pytest -q -p no:cacheprovider
```
