# log

Журнал изменений вики. Только дописываем в конец.

## 2026-12-05

- **init**: создана вики по [[SCHEMA]], каталог [[index]].
- **ingest**: заметка про связку PageIndex + SGR и разбор стека R77 AI (пересказ анонса из Telegram).
  Созданы: [[vectorless-rag-pageindex]], [[schema-guided-reasoning]], [[document-parsing]],
  [[hybrid-hierarchical-rag]], [[comparison-retrieval-approaches]], [[case-r77-financial-reports]].
- **ingest**: общие знания по RAG → [[rag-overview]], [[chunking]], [[embeddings]], [[hybrid-search]],
  [[reranking]], [[graphrag]], [[evaluation]], [[observability]].
- **case**: сквозной пример [[case-financial-rag-trading-bot]].
- **examples**: `examples/rrf.py`, `examples/pageindex_sgr.py` + тесты (7 passed).
- **lint + fact-check**: сверил утверждения с первоисточниками.
  - [[vectorless-rag-pageindex]]: формат узла и двухшаговый поиск — по README PageIndex (MIT, Vectify AI);
    мультимодальный PageIndex Agent (ноябрь 2026) подтверждён разделом Updates, снята пометка «не проверено»;
    добавлены облачный режим без OCR и заявленные 98,7% на FinanceBench.
  - [[case-r77-financial-reports]]: найден первоисточник — [анонс](https://t.me/r77_ai/371) и
    [запись](https://t.me/r77_ai/377) вебинара от 03.12.2026; стек и причины выбора подтверждены,
    пометка оставлена только на реконструкции конвейера.
  - [[document-parsing]]: Heron (RT-DETRv2, arXiv:2509.11720), TableFormer, список OCR-движков Docling.
  - [[schema-guided-reasoning]]: паттерны Cascade / Routing / Cycle, constrained decoding, `sgr-agent-core`.
  - [[graphrag]]: статья Edge и др. (2024), режимы local / global / DRIFT / basic, режим поддержки репозитория.
  - [[hybrid-search]]: RRF — Cormack, Clarke, Büttcher (SIGIR 2009), k = 60; дефолты BM25 в Lucene.
  - [[case-financial-rag-trading-bot]]: эндпоинты data.sec.gov, формат факта companyfacts, ловушка `fy`/`fp`,
    `acceptanceDateTime`, сроки 10-K/10-Q, ввод Inline XBRL.
  - [[evaluation]], [[observability]]: названия метрик RAGAS, лицензия и OpenTelemetry у Langfuse.
  - Lint: все `[[ссылки]]` разрешаются, страниц-сирот нет.
