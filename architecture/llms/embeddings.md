# Текстовые эмбеддинги

Шпаргалка, чтобы освежить знания о текстовых эмбеддингах: как устроены модели, на что смотреть при выборе
и какие открытые модели я держу в голове. Как эмбеддинги используются в RAG, описано на странице
[RAG-вики: эмбеддинги](rag-wiki/embeddings.md).

Свойства векторов из этой заметки (косинус vs dot, обрезка Matryoshka, память int8 и binary) проверены тестами
в [machine-learning/examples/ml_checks](../../machine-learning/examples/ml_checks/README.md).

## Bi-encoder, cross-encoder, late interaction

| | Bi-encoder | Cross-encoder | Late interaction (ColBERT) |
|---|---|---|---|
| Как работает | запрос и документ кодируются **отдельно** в один вектор, сравниваются косинусом | пара (запрос, документ) подаётся в модель **вместе**, на выходе одно число релевантности | каждый токен — свой вектор, скор = сумма по токенам запроса максимального сходства с токенами документа (MaxSim) |
| Индекс | векторы документов считаются заранее | невозможен: нужен прогон модели на каждую пару | векторы токенов считаются заранее, индекс в десятки раз больше |
| Скорость | быстро, ANN-поиск по миллионам | медленно, $O(N)$ прогонов на запрос | посередине |
| Точность | ниже | выше | близко к cross-encoder |
| Роль | первичный поиск (top-100) | реранкинг top-N, см. [RAG-вики: реранкинг](rag-wiki/reranking.md) | поиск или реранкинг |

Стандартная связка: bi-encoder (часто вместе с BM25, см. [гибридный поиск](rag-wiki/hybrid-search.md)) находит кандидатов,
cross-encoder переранжирует.

## Как получается вектор

- **Pooling**: CLS-токен (BERT-подобные модели, FRIDA), среднее по токенам (sentence-transformers, E5),
  последний токен (модели на основе декодеров, например Qwen3-Embedding).
- **Обучение**: контрастивное (InfoNCE) на парах (запрос, релевантный документ) с in-batch негативами и hard negatives.
- **Асимметричные префиксы и инструкции**: многие модели ждут разный префикс у запроса и у документа:
  `query: ` / `passage: ` у E5, `search_query: ` / `search_document: ` у nomic и FRIDA,
  инструкцию задачи у Qwen3-Embedding. Без префикса качество заметно падает.

> **Ловушка.** Индексировать документы с одним префиксом, а запросы кодировать без него или с другим.
> Ошибки нет, просто поиск тихо работает хуже.

## Размерность и Matryoshka

Типичные размерности: 384 (MiniLM), 768 (base-модели), 1024 (large), 2560–4096 (модели на основе LLM).
Чем больше размерность, тем больше память индекса и медленнее поиск; качество растёт не пропорционально.

**Matryoshka Representation Learning (MRL)** обучает модель так, чтобы префикс вектора (первые 64, 128, 256... компонент)
сам был хорошим эмбеддингом. Тогда вектор можно обрезать без переобучения: дешёвый поиск по короткому префиксу,
переранжирование по полному вектору. Поддерживают, например, nomic-embed-text-v1.5, jina-embeddings-v3, Qwen3-Embedding.

> **Ловушка.** После обрезки вектор нужно снова нормировать, иначе косинус и dot product разойдутся.
> Обрезать вектор модели, обученной без MRL, можно, но качество падает сильнее.

## Нормализация: косинус, dot product, L2

- Для нормированных векторов косинус равен скалярному произведению, а $\lVert a - b \rVert^2 = 2 - 2\cos(a, b)$:
  ранжирование по всем трём метрикам одинаковое. Поэтому обычно нормирую при индексации
  (`normalize_embeddings=True` в sentence-transformers) и использую dot product: он быстрее.
- Без нормализации dot product учитывает длину вектора: длинный вектор может обогнать более близкий по направлению.
  Это осмысленно только если модель обучена под dot product (так бывает, например, у части моделей семейства DPR).
- Метрика в векторной БД должна совпадать с той, под которую обучена модель (см. model card).

## Квантизация

| Формат | Байт на компоненту | Экономия vs float32 | 1 млн векторов × 1024 | Комментарий |
|---|---|---|---|---|
| float32 | 4 | 1× | ≈4.1 ГБ | исходный |
| float16 / bfloat16 | 2 | 2× | ≈2 ГБ | почти без потерь |
| int8 (scalar) | 1 | 4× | ≈1 ГБ | нужна калибровка диапазонов по выборке, потери небольшие |
| binary (1 бит, знак компоненты) | 1/8 | 32× | 128 МБ | сравнение по расстоянию Хэмминга (XOR + popcount); качество восстанавливают rescoring'ом по float-вектору для top-k |

Квантизация и Matryoshka комбинируются. Потери качества зависят от модели. В блоге Hugging Face на mxbai-embed-large-v1
(MTEB Retrieval) binary сохраняет около 92.5% качества без rescoring и около 96.5% с ним, int8 с rescoring — около 99%.
На своих данных я это не перепроверял.

## Мультиязычность и русский язык

- Для вопросов на русском по документам на английском (и наоборот) нужна мультиязычная модель,
  где тексты разных языков с одним смыслом лежат рядом: bge-m3, multilingual-e5, jina-embeddings-v3, Qwen3-Embedding.
- all-MiniLM-L6-v2 и nomic-embed-text-v1.5 — английские, русский текст они кодируют плохо.
- Русскоязычные модели: FRIDA и ru-en-RoSBERTa (ai-forever), USER-bge-m3 (deepvk, bge-m3, адаптированная под русский).

## Бенчмарки: MTEB и ruMTEB

- **MTEB** (Massive Text Embedding Benchmark, 2022): задачи retrieval, reranking, classification, clustering, STS,
  pair classification, summarization. Лидерборд на Hugging Face. **MMTEB** (2025) — расширенная мультиязычная версия
  на сотни языков.
- **ruMTEB** (SaluteDevices, NAACL 2025): 23 задачи на русском в формате MTEB, 17 из них новые.
  В той же статье представлена модель ru-en-RoSBERTa.

> **Ловушка.** Средний балл MTEB — не про мою задачу. Смотрю колонку Retrieval на моём языке, проверяю,
> не обучалась ли модель на train-частях тестовых датасетов, и обязательно меряю на своих вопросах
> ([оценка RAG](rag-wiki/evaluation.md), [метрики](metrics.md)).

## Модели

Формат карточки:

```
Name:
Description:
Source:
HF:
Dataset:
Score:
Authors:
Dim / Context / Params:
License:
```

Числа проверены по model card на Hugging Face в декабре 2026 года, если не помечено иначе. Баллы MTEB
у разных версий лидерборда несравнимы, поэтому привожу их только там, где авторы явно указали версию и дату.

### KaLM-Embedding

```
Name: KaLM-Embedding (V1, V2)
Description: эмбеддинг-модель на основе декодера Qwen2-0.5B; в V2 убрана causal-маска (двунаправленное внимание) и используется mean pooling
Source: https://arxiv.org/abs/2501.01028 (V1), https://arxiv.org/abs/2506.20923 (V2)
HF: https://huggingface.co/HIT-TMG
Dataset: MTEB (английский и китайский)
Score: авторы заявляют лучший результат среди моделей до 0.5B; цифры self-reported
Authors: Text Machine Group (TMG), Harbin Institute of Technology (Shenzhen)
Dim / Context / Params: 896 / 32k / 0.5B (KaLM-embedding-multilingual-mini-instruct-v2)
License: ⚠️ не проверено
```

> Раньше здесь стояла ссылка на arXiv 2412.04948, но это другая работа с похожим названием
> («KaLM: Knowledge-aligned Autoregressive Language Modeling via Dual-view Knowledge Graph Contrastive Learning»):
> она про выравнивание LLM со знаниями из графа знаний, а не про эмбеддинг-модель.

### BAAI bge-m3

```
Name: bge-m3
Description: M3 = multi-linguality, multi-functionality, multi-granularity. Один проход даёт dense-вектор, sparse-веса токенов (как у BM25) и multi-vector (ColBERT)
Source: https://arxiv.org/abs/2402.03216
HF: https://huggingface.co/BAAI/bge-m3
Dataset: MIRACL, MKQA, MLDR (по статье)
Score: —
Authors: BAAI (Beijing Academy of Artificial Intelligence)
Dim / Context / Params: 1024 / 8192 / ≈0.57B (основа XLM-RoBERTa-large) ⚠️ число параметров не проверено
License: MIT
```

### intfloat multilingual-e5-large

```
Name: multilingual-e5-large
Description: мультиязычный bi-encoder, 24 слоя; обязательные префиксы "query: " и "passage: " (для симметричных задач — "query: " у обоих текстов)
Source: https://arxiv.org/abs/2402.05672
HF: https://huggingface.co/intfloat/multilingual-e5-large
Dataset: MTEB
Score: —
Authors: Microsoft
Dim / Context / Params: 1024 / 512 / ≈0.56B ⚠️ число параметров не проверено
License: MIT
```

### sentence-transformers all-MiniLM-L6-v2

```
Name: all-MiniLM-L6-v2
Description: маленькая быстрая английская модель, классический бейзлайн; обучалась на последовательностях до 128 токенов, вход длиннее 256 word pieces обрезается
Source: https://www.sbert.net
HF: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
Dataset: —
Score: —
Authors: sentence-transformers
Dim / Context / Params: 384 / 256 / ≈22M ⚠️ число параметров не проверено
License: Apache-2.0
```

### nomic-embed-text-v1.5

```
Name: nomic-embed-text-v1.5
Description: английская модель с длинным контекстом и Matryoshka (768, 512, 256, 128, 64); обязательные префиксы search_document, search_query, clustering, classification
Source: https://arxiv.org/abs/2402.01613
HF: https://huggingface.co/nomic-ai/nomic-embed-text-v1.5
Dataset: MTEB
Score: —
Authors: Nomic AI
Dim / Context / Params: 768 / 8192 / ≈0.1B
License: Apache-2.0
```

### jina-embeddings-v3

```
Name: jina-embeddings-v3
Description: мультиязычная модель с task LoRA-адаптерами (retrieval query/passage, text matching, classification, separation; адаптеры — меньше 3% параметров) и Matryoshka до 32 компонент
Source: https://arxiv.org/abs/2409.10173
HF: https://huggingface.co/jinaai/jina-embeddings-v3
Dataset: MTEB
Score: —
Authors: Jina AI
Dim / Context / Params: 1024 / 8192 / ≈570M
License: CC BY-NC 4.0 (некоммерческая, для коммерции нужен договор с Jina)
```

### Qwen3-Embedding

```
Name: Qwen3-Embedding (0.6B, 4B, 8B)
Description: эмбеддинги на основе Qwen3, понимают инструкцию задачи в запросе, поддерживают Matryoshka (произвольная размерность от 32 до максимума); в линейке есть и Qwen3-Reranker
Source: https://arxiv.org/abs/2506.05176
HF: https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
Dataset: MMTEB (multilingual)
Score: 8B — 70.58, первое место на лидерборде MTEB multilingual на 5 июня 2025; 4B — 69.45; 0.6B — 64.33
Authors: Alibaba, команда Qwen
Dim / Context / Params: 1024 / 32k / 0.6B; 2560 / 32k / 4B; 4096 / 32k / 8B
License: Apache-2.0 (вся линейка, по техническому отчёту)
```

### ai-forever FRIDA

```
Name: FRIDA
Description: русско-английская модель на основе энкодера FRED-T5-1.7B, CLS pooling; рекомендуемые префиксы search_query: / search_document:, paraphrase:, categorize: и другие
Source: https://habr.com/ru/articles/909924
HF: https://huggingface.co/ai-forever/FRIDA
Dataset: ruMTEB
Score: по словам авторов, первое место на русскоязычном MTEB на 20.05.2025
Authors: ai-forever (SaluteDevices)
Dim / Context / Params: 1536 (d_model энкодера по config.json) / 512 / ≈0.8B
License: MIT
```

### deepvk USER-bge-m3

```
Name: USER-bge-m3
Description: bge-m3, урезанная до русского и английского словаря и дообученная под русский; качество на других языках не оценивалось
Source: https://huggingface.co/deepvk/USER-bge-m3
HF: https://huggingface.co/deepvk/USER-bge-m3
Dataset: ruMTEB
Score: —
Authors: deepvk
Dim / Context / Params: 1024 / ⚠️ не проверено / ≈0.4B
License: Apache-2.0
```

## Источники
- [Reimers, Gurevych — Sentence-BERT](https://arxiv.org/abs/1908.10084)
- [Khattab, Zaharia — ColBERT](https://arxiv.org/abs/2004.12832)
- [Kusupati et al. — Matryoshka Representation Learning](https://arxiv.org/abs/2205.13147)
- [Hugging Face — Embedding Quantization](https://huggingface.co/blog/embedding-quantization)
- [Muennighoff et al. — MTEB](https://arxiv.org/abs/2210.07316)
- [MMTEB: Massive Multilingual Text Embedding Benchmark](https://arxiv.org/abs/2502.13595)
- [Snegirev et al. — ruMTEB benchmark and Russian embedding model design](https://arxiv.org/abs/2408.12503)
- [MTEB Leaderboard](https://huggingface.co/spaces/mteb/leaderboard)
- Model cards по ссылкам в карточках выше
