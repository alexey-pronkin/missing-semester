---
title: Парсинг документов (PDF → структура)
type: technique
tags: [parsing, ocr, layout, tables, vlm, docling]
sources:
  - https://github.com/docling-project/docling
  - https://docling-project.github.io/docling/concepts/OCR/
  - https://arxiv.org/abs/2509.11720
  - https://huggingface.co/docling-project/docling-layout-heron
  - https://github.com/RapidAI/RapidOCR
  - https://github.com/PaddlePaddle/PaddleOCR
updated: 2026-12-05
---

# Парсинг документов

**TL;DR.** Качество RAG по отчётности упирается не в LLM, а в то, насколько правильно PDF превратился
в текст + таблицы + заголовки + номера страниц. Ошибку парсинга не исправит ни один ретривер.

## Подзадачи

| Подзадача | Что делает | Инструменты |
|---|---|---|
| Текстовый слой | достаёт уже имеющийся текст из «цифрового» PDF | pypdfium2, pdfplumber, PyMuPDF |
| OCR | распознаёт текст на сканах / картинках | RapidOCR, PaddleOCR, Tesseract, EasyOCR, ocrmac (macOS Vision) |
| Layout detection | находит блоки: заголовок, абзац, таблица, рисунок, колонтитул | модель Heron в Docling, DocLayout-YOLO, LayoutLM-семейство |
| Table structure | восстанавливает строки/колонки/объединённые ячейки | TableFormer (Docling), Table Transformer |
| Reading order | правильный порядок в многоколоночной вёрстке | Docling, Marker, MinerU |
| VLM-парсинг | модель «смотрит» на страницу целиком и отдаёт markdown/JSON | GraniteDocling и SmolDocling (Docling), Qwen-VL-семейство, olmOCR и др. |

**Docling** собирает это в один конвейер: PDF → `DoclingDocument`
(иерархия, таблицы, страницы, bbox) → экспорт в Markdown, HTML, JSON, DocTags.

| Компонент | Что это |
|---|---|
| Происхождение | проект начат командой AI for Knowledge в IBM Research Zurich, сейчас в организации `docling-project`; код под MIT, у моделей свои лицензии |
| Heron | модель layout-анализа по умолчанию: детектор RT-DETRv2, 17 классов блоков. Есть вариант `heron-101` (бэкбон ResNet-101): по техотчёту [arXiv:2509.11720](https://arxiv.org/abs/2509.11720) 78% mAP и 28 мс на страницу на одной A100 |
| TableFormer | модель структуры таблиц, режимы `fast` и `accurate` |
| OCR | подключаемый движок: RapidOCR, EasyOCR, Tesseract (`tesseract-CLI` и `tesserocr`), ocrmac (macOS), Nemotron-OCR; есть отправка OCR на удалённый сервер инференса (KServe v2) |
| VLM-конвейер | альтернатива классическому: страницу целиком читает VLM, например GraniteDocling |

Какой OCR-движок выбирается по умолчанию, зависит от версии Docling: в документации и примерах разных версий
написано по-разному, поэтому движок я указываю явно (`ocr_options`).

## Ленивый OCR (lazy OCR)

Дорогие шаги — только там, где нужно:

```text
для каждой страницы:
  есть нормальный текстовый слой?  → берём его (миллисекунды)
  иначе / мусор (мало символов, битая кодировка) → OCR
  есть таблица со сложной структурой / график / низкая уверенность → VLM
```

- Экономит GPU: в «цифровых» 10-K подавляющая часть страниц не требует OCR.
- Можно отложить ещё дальше: VLM запускать **по запросу**, только для страниц, которые выбрал ретривер.
- Экономии мало, если для задачи всё равно нужно прочитать весь документ целиком.

## В нашем примере

- 10-K/10-Q с SEC EDGAR — HTML/iXBRL, часто проще парсить HTML, а числа брать из **XBRL**
  (машиночитаемые факты с тегами us-gaap) — см. [[case-financial-rag-trading-bot]].
- Годовые отчёты по МСФО и презентации — PDF, нужны layout + TableFormer.
- Сохранять у каждой таблицы: страницу, заголовок, **единицы и масштаб** («в млн руб.»), период колонок.

## Подводные камни

- Масштаб («in thousands») обычно в шапке таблицы, а не в ячейке — его легко потерять при [[chunking]].
- Отрицательные числа в скобках `(1,234)`, сноски `¹`, тире вместо нуля.
- Колонки с разными периодами (2025 / 2024) — путаница периодов = неверный сигнал боту.

## См. также

[[vectorless-rag-pageindex]] (дерево строится из результата парсинга) · [[hybrid-hierarchical-rag]]
