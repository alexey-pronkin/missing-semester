---
title: Schema-Guided Reasoning (SGR)
type: technique
tags: [structured-output, agents, pydantic]
sources:
  - https://abdullin.com/schema-guided-reasoning/
  - https://abdullin.com/schema-guided-reasoning/patterns
  - https://github.com/vamplabAI/sgr-agent-core
updated: 2026-12-05
---

# Schema-Guided Reasoning (SGR)

**TL;DR.** Развитие structured output: JSON-схемой ограничивается не только финальный ответ,
но и **промежуточные шаги рассуждения и решения**. Модель возвращает не свободный текст,
а объект «что я выяснил и что делать дальше»; оркестратор исполняет действие и возвращает результат.
Код: [examples/pageindex_sgr.py](examples/pageindex_sgr.py).

Подход и термин описывает Ринат Абдуллин ([abdullin.com/schema-guided-reasoning](https://abdullin.com/schema-guided-reasoning/)).
По его формулировке, схема задаёт, какие шаги рассуждения обязательны, в каком порядке они идут и на что модель
должна обратить внимание, а соблюдение схемы обеспечивает **constrained decoding** (structured output у провайдера
или в движке инференса: vLLM, SGLang, TensorRT-LLM, ollama). Модель с режимом рассуждения для этого не нужна.

## Три паттерна

По странице [SGR Patterns](https://abdullin.com/schema-guided-reasoning/patterns):

| Паттерн | Что делает | Пример автора |
|---|---|---|
| **Cascade** | заставляет пройти заранее заданные шаги по порядку | оценка кандидата: краткое резюме → оценка навыков 1–10 → решение hire / reject / hold |
| **Routing** | заставляет явно выбрать одну ветку из нескольких; у каждой ветки свои обязательные поля | триаж обращения (железо / софт); выбор одного инструмента из списка |
| **Cycle** | заставляет повторить шаг рассуждения нужное число раз | от 2 до 4 факторов риска, у каждого оценка серьёзности; список вызовов инструментов, которые можно выполнить параллельно |

Паттерны комбинируются: `SGRStep` ниже — это Cascade (поля по порядку), внутри которого Routing
(`next_action`) и Cycle (`evidence: list[...]`).

## Пример схемы шага

```python
class Evidence(BaseModel):
    metric: str
    value: Decimal
    unit: Literal["USD", "RUB"]
    scale: Literal[1, 1_000, 1_000_000, 1_000_000_000]
    page: int
    quote: str                      # дословная цитата — проверяется кодом


class SGRStep(BaseModel):
    target_metrics: list[str]       # что ещё ищем
    reasoning: str                  # коротко, зачем шаг
    selected_nodes: list[str] = []
    pages_to_read: list[int] = []
    evidence: list[Evidence] = []
    next_action: Literal["select_nodes", "read_pages", "extract", "finish"]
```

## Цикл оркестратора

```text
state → LLM.step(state) → SGRStep (валидируется Pydantic)
        match next_action:
          select_nodes → запомнить узлы
          read_pages   → отдать текст страниц
          extract      → принять evidence, только если цитата реально есть на странице
          finish       → выход
```

## Зачем

| Свободный CoT | SGR |
|---|---|
| Рассуждение — текст, парсить регулярками | Рассуждение — типизированный объект |
| Модель может «перепрыгнуть» шаги | Порядок шагов задаёт схема (поля идут в нужном порядке) |
| Сложно тестировать | Каждый шаг валидируется и логируется ([[observability]]) |
| Сложно на слабых/локальных моделях | Constrained decoding вытягивает и небольшие модели |

Порядок полей в схеме важен: модель генерирует их последовательно, поэтому сначала «что ищем / почему»,
потом решение (`next_action`).

Абдуллин пишет, что SGR особенно помогает локальным моделям и что прирост точности на 5–10% —
обычное дело. Это его наблюдение на проектах, а не опубликованный бенчмарк.

## Чем это не является

- Не новая модель и не обучение. Это дисциплина промптинга + structured output + оркестратор.
- Концептуально близко к tool use / function calling и графам агентов (LangGraph и т.п.):
  SGR формализует, **в каком виде** модель принимает решения.

## Подводные камни

- Слишком большая схема → модель путается; лучше несколько маленьких схем на разные фазы.
- `Literal` / enum — для действий, `Decimal` — для денег, явные единицы и масштаб.
- Схема не гарантирует правду: значения всё равно проверяются кодом.

## Реализации

- [vamplabAI/sgr-agent-core](https://github.com/vamplabAI/sgr-agent-core) — open-source фреймворк (MIT)
  для агентов на SGR: пакет `sgr-agent-core` на PyPI, агенты описываются YAML-конфигом,
  сервер отдаёт OpenAI-совместимый API.
- Свой минимальный оркестратор — [examples/pageindex_sgr.py](examples/pageindex_sgr.py): Pydantic-схема шага
  и цикл `match next_action`.

## В нашем примере

Каждый факт для бота — `Evidence` с единицами, масштабом, периодом и цитатой;
числа сравнивает и пересчитывает Python. См. [[case-financial-rag-trading-bot]].

## См. также

[[vectorless-rag-pageindex]] · [[hybrid-hierarchical-rag]]
