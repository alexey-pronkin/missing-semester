---
title: Hybrid search (BM25 + dense + RRF)
type: technique
tags: [retrieval, bm25, rrf, embeddings]
sources:
  - https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf
  - https://lucene.apache.org/core/10_0_0/core/org/apache/lucene/search/similarities/BM25Similarity.html
updated: 2026-12-05
---

# Hybrid search

**TL;DR.** Два ретривера с разными ошибками — лексический (BM25) и семантический (dense) —
и слияние рангов через RRF. Стандарт для прод-поиска по многим документам.
Код: [examples/rrf.py](examples/rrf.py).

## BM25

Лексический поиск: ищет точные слова, учитывает их редкость (IDF) и насыщение частоты (k1) с
нормализацией по длине документа (b).

```text
score(D, Q) = Σ_q IDF(q) · f(q,D)·(k1+1) / ( f(q,D) + k1·(1 − b + b·|D|/avgdl) )
k1 ≈ 1.2–2.0,  b ≈ 0.75
```

В Lucene (а значит, в Elasticsearch и OpenSearch) по умолчанию `k1 = 1.2`, `b = 0.75`. Lucene ведёт формулу
от статьи Робертсона и соавторов «Okapi at TREC-3» (1994). `k1` задаёт, как быстро насыщается вклад частоты
термина, `b ∈ [0, 1]` — насколько сильно нормировать по длине документа (`b = 0` — не нормировать).
Значения по умолчанию — не оптимум для любого корпуса: на своих данных их стоит подобрать.

Силён на тикерах, кодах, названиях статей отчётности («Net income», «EBITDA»), числах.

## Dense

Косинус эмбеддингов ([[embeddings]]). Ловит перефразы («top line» ≈ revenue), другой язык.

## RRF (Reciprocal Rank Fusion)

```text
RRF(d) = Σ_i 1 / (k + rank_i(d)),   k = 60, rank с 1
```

Метод предложен в статье Cormack, Clarke, Büttcher, [Reciprocal Rank Fusion outperforms Condorcet and
individual Rank Learning Methods](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf) (SIGIR 2009).
`k = 60` авторы зафиксировали в пилотном эксперименте: значение оказалось близким к оптимальному,
а сам выбор k не критичен. На данных TREC RRF обошёл и Condorcet Fuse, и отдельные learning-to-rank методы.

- Работает с **рангами**, а не со скорами — не нужно нормировать несравнимые BM25 и косинус.
- k сглаживает: разница между 1-м и 2-м местом не огромная.
- Документ, который высоко в обоих списках, выигрывает.

## Варианты слияния

| Метод | Плюсы | Минусы |
|---|---|---|
| RRF | без настройки, устойчив | игнорирует «насколько» один лучше другого |
| Взвешенная сумма нормированных скоров | можно тюнить α | нужна нормировка, чувствителен к распределениям |
| Learned sparse (SPLADE и др.) | одна модель с лексикой и семантикой | своя инфраструктура |
| Reranker поверх объединения | лучшее качество | задержка ([[reranking]]) |

## В нашем примере

Глобальный поиск по корпусу филингов: фильтр `ticker` + `filing_date <= t`, затем BM25 + dense + RRF,
затем reranker. Внутри выбранного документа — навигация по дереву ([[hybrid-hierarchical-rag]]).

## См. также

[[reranking]] · [[comparison-retrieval-approaches]]
