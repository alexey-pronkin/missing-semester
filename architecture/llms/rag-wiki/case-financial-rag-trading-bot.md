---
title: "Кейс: RAG по финансовым документам для торгового бота"
type: case
tags: [case, finance, trading, xbrl, point-in-time]
sources:
  - https://www.sec.gov/search-filings/edgar-application-programming-interfaces
  - https://www.sec.gov/structureddata/osd-inline-xbrl.html
  - https://www.sec.gov/developer
  - https://www.sec.gov/corpfin/operating-company-inline-xbrl-filing-tagged-dataoperating-company-inline-xbrl-filing
  - https://www.sec.gov/fast-answers/answers-form10khtm.html
updated: 2026-12-05
---

# Кейс: RAG по финансовым документам для торгового бота

**TL;DR.** Бот должен получать **структурированные факты с датой появления и цитатой**, а не прозу.
LLM ищет и извлекает, Python проверяет и считает, а время доступности документа соблюдается строго,
чтобы в бэктесте не было заглядывания в будущее.

## Источники

| Источник | Формат | Что даёт |
|---|---|---|
| SEC EDGAR 10-K / 10-Q | HTML + **inline XBRL** | отчётность, MD&A, риски |
| SEC 8-K (в т.ч. Item 2.02 — результаты) | HTML, пресс-релизы | события, предварительные результаты |
| XBRL company facts (`data.sec.gov/api/xbrl/companyfacts/...`) | JSON | готовые числовые факты по тегам us-gaap |
| Earnings call transcripts | текст | прогнозы менеджмента, тон, ответы на вопросы |
| Годовые отчёты по МСФО, презентации | PDF | таблицы, сегменты (часто без XBRL) |

> SEC требует в запросах к EDGAR осмысленный `User-Agent` (название и контактный email) и не больше
> 10 запросов в секунду на пользователя; при превышении IP могут заблокировать. Ключ API не нужен.

### API data.sec.gov

| Эндпоинт | Что отдаёт |
|---|---|
| `data.sec.gov/submissions/CIK##########.json` | история филингов: `accessionNumber`, `form`, `filingDate`, `reportDate`, **`acceptanceDateTime`**, `isInlineXBRL` |
| `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` | все XBRL-факты компании, по тегам (`us-gaap`, `dei`) и единицам |
| `data.sec.gov/api/xbrl/companyconcept/CIK##########/us-gaap/<Tag>.json` | один тег одной компании |
| `data.sec.gov/api/xbrl/frames/us-gaap/<Tag>/USD/CY2019Q1I.json` | срез по всем компаниям: один, последний поданный факт на компанию за календарный период (`CY####`, `CY####Q#`, `I` — на дату) |

CIK — 10 цифр с ведущими нулями. JSON обновляются в течение дня по мере публикации филингов
(задержка XBRL API обычно меньше минуты), архивы `companyfacts.zip` и `submissions.zip` пересобираются
каждую ночь.

Факт в companyfacts выглядит так (Apple, тег `RevenueFromContractWithCustomerExcludingAssessedTax`,
проверено запросом 2026-12-05):

```json
{"start": "2025-09-28", "end": "2026-09-26", "val": 478834000000,
 "accn": "0000320193-26-000026", "fy": 2026, "fp": "FY", "form": "10-K",
 "filed": "2026-11-03", "frame": "CY2026"}
```

> **Ловушка.** `fy`/`fp` — это год и период **филинга**, а не самого факта: сравнительные цифры прошлого года
> в 10-K приходят с `fy` текущего. Период факта — по `start`/`end`. А `filed` — только дата без времени;
> для point-in-time брать `acceptanceDateTime` из submissions по `accn`.

`val` уже в единицах (`USD`, `shares`, `USD/shares`), без «in thousands»: проблемы масштаба в XBRL нет.

### Inline XBRL

SEC приняла требование Inline XBRL 28 июня 2018 года (Release 33-10514) с поэтапным вводом:
large accelerated filers по US GAAP — за отчётные периоды, заканчивающиеся 15 июня 2019 года и позже,
accelerated filers — с 15 июня 2020 года, остальные — с 15 июня 2021 года. Inline XBRL обязателен
для финансовой отчётности и титульной страницы в 10-K и 10-Q, для титульной страницы 8-K,
у иностранных эмитентов — в 20-F и 40-F. До этого XBRL шёл отдельным файлом рядом с HTML.

### XBRL вместо парсинга PDF

Если факт есть в XBRL — **берите его оттуда**: значение, единица, период, масштаб уже размечены.
RAG по тексту нужен для того, чего нет в XBRL: прогнозы, причины изменений, риски, сегментные комментарии,
отчёты без XBRL. И XBRL же — бесплатный эталон для [[evaluation]] извлечения из PDF.

## Архитектура

```text
           ОФЛАЙН (по мере выхода документов)                    ОНЛАЙН (момент решения t)
┌──────────────────────────────────────────────────┐    ┌──────────────────────────────────────┐
│ EDGAR / IR-сайты → загрузка, filing_date, accepted │    │ запрос: факты по тикеру на момент t   │
│ → парсинг (lazy OCR) → дерево + чанки + индекс     │    │ → SELECT facts WHERE available_at ≤ t │
│ → SGR-извлечение KPI → Python-валидация            │    │ → сигнал (детерминированный код)      │
│ → таблица facts (с цитатами и available_at)        │────► │                                      │
└──────────────────────────────────────────────────┘    └──────────────────────────────────────┘
```

Тяжёлое (парсинг, LLM, VLM) — офлайн, когда документ вышел. В момент решения бот читает готовые факты
из БД: миллисекунды, без LLM в критическом пути.

## Point-in-time и look-ahead bias

Главная ловушка бэктеста: использовать данные, которых в момент решения ещё не было.

- У каждого документа и факта хранить **`available_at`** — момент публикации (для EDGAR — время acceptance),
  а не конец отчётного периода. Сроки подачи после конца периода: 10-K — 60 дней у large accelerated filers,
  75 у accelerated, 90 у остальных; 10-Q — 40, 40 и 45 дней. Поэтому годовой отчёт за 2025 календарный год
  появляется в феврале–марте 2026, а иногда и позже.
- Любой поиск — с фильтром `available_at <= t`, в том числе в векторном индексе.
- **Пересчёты (restatements)** и 10-K/A: хранить все версии факта; на момент t брать последнюю известную на t.
- Эмбеддинги и summary не должны «протекать» будущим: summary узла, сгенерированный по более позднему документу,
  — тоже утечка.
- LLM сама «знает» будущее (из обучающих данных): в бэктесте это скрытая утечка. Не давать модели решать,
  только извлекать из переданного текста.

## Схема факта (SGR)

```python
class Period(BaseModel):
    fiscal_year: int
    fiscal_period: Literal["FY", "Q1", "Q2", "Q3", "Q4", "H1", "9M"]
    end_date: date


class FinancialFact(BaseModel):
    ticker: str
    metric: Literal["revenue", "net_income", "operating_income", "eps_diluted",
                    "total_assets", "total_liabilities", "total_equity", "guidance_revenue"]
    value: Decimal
    currency: Literal["USD", "RUB", "EUR"]
    scale: Literal[1, 1_000, 1_000_000, 1_000_000_000]   # «in thousands» — частая ошибка
    period: Period
    is_guidance: bool = False                            # прогноз менеджмента ≠ факт
    source_doc: str                                      # accession number / URL
    page_or_node: str                                    # страница или node_id дерева
    quote: str                                           # дословная цитата
    available_at: datetime
```

Извлечение — циклом SGR-шагов ([[schema-guided-reasoning]]) с навигацией по дереву
([[vectorless-rag-pageindex]]). Рабочий мини-пример: [examples/pageindex_sgr.py](examples/pageindex_sgr.py).

## Детерминированные проверки (Python, не LLM)

- `quote` действительно есть на указанной странице.
- Тождество баланса: **Активы = Обязательства + Капитал** (с допуском на округление).
- Валовая прибыль = Выручка − Себестоимость; сумма сегментов ≈ итог.
- EPS ≈ Чистая прибыль / число акций (разводнённых).
- Сверка с XBRL, если он есть; расхождение → факт в карантин, а не в бота.
- Масштаб: значение не отличается от прошлого периода в ~1000 раз (признак потерянного «in thousands»).

## Риски

| Риск | Защита |
|---|---|
| Галлюцинированное число | цитата + проверка кодом + сверка с XBRL |
| LLM «посчитала» маржу/рост | LLM никогда не считает: всё в Python на `Decimal` |
| Перепутан период (2025 vs 2024) | период в схеме, проверка по шапке таблицы |
| Прогноз принят за факт | `is_guidance`, отдельная метрика |
| Look-ahead | `available_at`, версии фактов |
| Задержка | LLM только офлайн, онлайн — чтение БД |
| Дрейф качества | golden set, регрессия в CI ([[evaluation]]), трейсы ([[observability]]) |

## Кеширование

- Результат парсинга — по хешу файла.
- Дерево и summary — по `(doc_id, версия парсера)`.
- SGR-извлечение — по `(doc_id, metric, версия промпта/модели)`.
- Смена модели → пересчёт с сохранением старых версий (для воспроизводимости бэктеста).

## Что бот получает на вход

Не «компания показала сильный квартал», а:

```json
{"ticker": "ACME", "metric": "revenue", "value": "4210000000", "currency": "USD",
 "period": {"fiscal_year": 2025, "fiscal_period": "FY"}, "available_at": "2026-02-20T21:05:00Z",
 "source_doc": "0000000000-26-000001", "page_or_node": "p.4", "quote": "Revenue: 4,210"}
```

Дальше: фичи (рост г/г, сюрприз к консенсусу, изменение прогноза) и сигнал — обычным кодом.

## См. также

[[hybrid-hierarchical-rag]] · [[document-parsing]] · [[case-r77-financial-reports]]
