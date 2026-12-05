---
title: Оценка RAG
type: concept
tags: [evaluation, metrics]
sources:
  - ../metrics.md
  - https://github.com/explodinggradients/ragas
  - https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/
updated: 2026-12-05
---

# Оценка RAG

**TL;DR.** Оценивать **отдельно** поиск и генерацию: если нужного фрагмента нет в контексте,
генерация не виновата. Общие метрики LLM — в [metrics.md](../metrics.md).

## Retrieval

| Метрика | Формула / смысл |
|---|---|
| Recall@k | доля вопросов, где хотя бы один релевантный фрагмент в top-k (или доля найденных релевантных) |
| Precision@k | доля релевантных среди top-k |
| MRR | среднее 1/rank первого релевантного |
| nDCG@k | учитывает градации релевантности и позицию |
| Hit rate навигации | для дерева: выбрала ли LLM правильный узел/страницу |

## Generation

| Метрика | Смысл |
|---|---|
| Faithfulness / groundedness | каждое утверждение ответа подтверждается контекстом |
| Answer relevance | ответ по вопросу |
| Context precision / recall | контекст релевантен / покрывает эталонный ответ |
| Citation accuracy | цитата реально есть на указанной странице (проверяется кодом!) |

В RAGAS эти метрики называются Context Precision, Context Recall, Context Entities Recall,
Noise Sensitivity, Response Relevancy (бывшая Answer Relevancy) и Faithfulness; есть и мультимодальные
версии (Multimodal Faithfulness, Multimodal Relevance). Названия сверял по документации RAGAS (stable, 2026-12-05).
Часть метрик считается через LLM-as-judge, поэтому судью тоже нужно проверять на размеченной выборке.

## Для извлечения фактов (наш пример)

Метрики «как в ML-извлечении», по полям:

- **exact match** значения после нормализации (единицы, масштаб, знак);
- точность периода (FY2025 vs FY2024);
- доля фактов с валидной цитатой;
- доля прошедших детерминированные проверки (Активы = Обязательства + Капитал).

Эталон — XBRL-факты для тех же филингов ([[case-financial-rag-trading-bot]]): бесплатная разметка.

## Практика

- Golden set 50–200 вопросов из реальных сценариев, версионировать вместе с кодом.
- Регрессионный прогон в CI при смене модели, промпта, чанкинга, парсера.

## См. также

[[observability]] · [[rag-overview]]
