# LLM

Заметки про LLM-приложения: эмбеддинги, метрики качества и RAG.

| Заметка | О чём |
|---|---|
| [Эмбеддинги](embeddings.md) | bi-encoder vs cross-encoder, Matryoshka, косинус vs dot, квантизация int8/binary, модели для русского, MTEB и ruMTEB, карточки открытых моделей (bge-m3, multilingual-e5, MiniLM, nomic, jina-v3, Qwen3-Embedding, FRIDA, KaLM) |
| [Метрики](metrics.md) | Recall@k, MRR, nDCG с формулами, BLEU/ROUGE и их ограничения, LLM-as-a-judge, faithfulness, проверки HHH |
| [RAG-вики](rag-wiki/index.md) | вики в стиле LLM Wiki: парсинг, чанкинг, гибридный поиск, реранкинг, PageIndex, SGR, оценка; кейс с финансовыми документами |

Формулы метрик поиска и свойства эмбеддингов проверяются тестами в
[machine-learning/examples/ml_checks](../../machine-learning/examples/ml_checks/README.md).
