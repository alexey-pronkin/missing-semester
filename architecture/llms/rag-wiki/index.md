# RAG wiki — index

Вики по RAG в стиле LLM Wiki: правила — [[SCHEMA]], журнал — [[log]].
Сквозной пример — RAG по финансовым документам для торгового бота.

## Обзор

| Страница | Тип | О чём |
|---|---|---|
| [[rag-overview]] | concept | конвейер RAG, варианты архитектур, где ломается |

## Подготовка документов

| Страница | Тип | О чём |
|---|---|---|
| [[document-parsing]] | technique | Docling, OCR, layout (Heron), TableFormer, VLM, lazy OCR |
| [[chunking]] | technique | стратегии нарезки, метаданные |
| [[embeddings]] | concept | эмбеддинги для поиска и их слабые места |

## Поиск

| Страница | Тип | О чём |
|---|---|---|
| [[hybrid-search]] | technique | BM25 + dense + RRF |
| [[reranking]] | technique | cross-encoders, late interaction, LLM-rerank |
| [[vectorless-rag-pageindex]] | technique | дерево документа, LLM-навигация |
| [[graphrag]] | technique | граф сущностей, local / global search, стоимость |
| [[hybrid-hierarchical-rag]] | technique | всё вместе по слоям |
| [[comparison-retrieval-approaches]] | comparison | Hybrid vs PageIndex vs GraphRAG |

## Агенты и рассуждение

| Страница | Тип | О чём |
|---|---|---|
| [[schema-guided-reasoning]] | technique | SGR: схема для шагов рассуждения, паттерны Cascade / Routing / Cycle |

## Качество и эксплуатация

| Страница | Тип | О чём |
|---|---|---|
| [[evaluation]] | concept | recall@k, MRR, faithfulness, метрики извлечения |
| [[observability]] | tool | трассировка, Langfuse |

## Кейсы

| Страница | Тип | О чём |
|---|---|---|
| [[case-financial-rag-trading-bot]] | case | факты из филингов для бота, point-in-time, XBRL |
| [[case-r77-financial-reports]] | case | стек Docling + PageIndex + SGR + Langfuse по анонсу вебинара R77 AI |

## Код

[examples/](examples/README.md) — BM25 + RRF, PageIndex-дерево + SGR-оркестратор, тесты.

## Рядом в репозитории

[../embeddings.md](../embeddings.md) · [../metrics.md](../metrics.md)
