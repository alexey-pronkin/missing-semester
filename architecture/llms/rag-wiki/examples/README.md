# examples

Минимальные реализации идей из вики, без сети и GPU.

| Файл | Что показывает | Страница |
|---|---|---|
| `rrf.py` | BM25 на чистом Python + «dense»-ранжирование + Reciprocal Rank Fusion | [hybrid-search](../hybrid-search.md) |
| `pageindex_sgr.py` | дерево документа как в PageIndex, SGR-шаги (Pydantic), оркестратор, проверка цитат и баланса в Python | [vectorless-rag-pageindex](../vectorless-rag-pageindex.md), [schema-guided-reasoning](../schema-guided-reasoning.md) |
| `test_examples.py` | тесты = документация поведения | — |

```bash
uv run --no-project --with pydantic --with pytest pytest -q -p no:cacheprovider
uv run --no-project --with pydantic python pageindex_sgr.py
python3 rrf.py
```

## Как подключить настоящую LLM

`RuleBasedLLM` реализует протокол `LLM.step(state) -> SGRStep`. Замените его классом, который
отдаёт модели состояние (вопрос, оглавление, прочитанные страницы) и требует ответ строго по схеме `SGRStep`.

**OpenAI-совместимый API (structured output; работает и с vLLM / llama.cpp server):**

```python
from openai import OpenAI

client = OpenAI()  # или OpenAI(base_url="http://localhost:8000/v1", api_key="-")

class OpenAILLM:
    def step(self, state):
        resp = client.beta.chat.completions.parse(   # в новых SDK: client.chat.completions.parse
            model="<model>",
            messages=[
                {"role": "system", "content": "Ты финансовый аналитик. Действуй строго по схеме."},
                {"role": "user", "content": state.model_dump_json(exclude={"trace"})},
            ],
            response_format=SGRStep,
        )
        return resp.choices[0].message.parsed
```

**Anthropic (tool use: схема шага = input_schema инструмента, принудительный вызов):**

```python
import anthropic

client = anthropic.Anthropic()

class ClaudeLLM:
    def step(self, state):
        msg = client.messages.create(
            model="<model>",
            max_tokens=2048,
            tools=[{"name": "sgr_step", "description": "Следующий шаг агента",
                    "input_schema": SGRStep.model_json_schema()}],
            tool_choice={"type": "tool", "name": "sgr_step"},
            messages=[{"role": "user", "content": state.model_dump_json(exclude={"trace"})}],
        )
        block = next(b for b in msg.content if b.type == "tool_use")
        return SGRStep.model_validate(block.input)
```

Имена моделей и детали SDK меняются — сверяйтесь с документацией провайдера.
Оркестратор (`run`) от провайдера не зависит: он по-прежнему проверяет цитаты и считает числа сам.
