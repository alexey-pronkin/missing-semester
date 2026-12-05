"""PageIndex-style tree navigation + Schema-Guided Reasoning (SGR), офлайн.

- Документ = дерево узлов как в PageIndex (node_id, title, start_index, end_index, summary, nodes).
- LLM на каждом шаге возвращает НЕ текст, а объект SGRStep (Pydantic) с next_action.
- Оркестратор исполняет действие и возвращает результат модели.
- Числа проверяет Python, а не LLM.

Вместо LLM — детерминированная заглушка RuleBasedLLM, чтобы пример работал без сети.
Реальную модель подключают, передав SGRStep как JSON-схему structured output / tool.
"""

from decimal import Decimal
from typing import Literal, Protocol

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# 1. Игрушечный годовой отчёт: страницы + дерево (оглавление с summary)
# ---------------------------------------------------------------------------
PAGES: dict[int, str] = {
    1: "ACME Corp Annual Report 2025. Letter to shareholders.",
    2: "Business overview: cloud software, 3 segments.",
    3: "Risk factors: FX, interest rates, competition.",
    4: "Consolidated statement of operations (in millions of USD). Revenue: 4,210. Cost of revenue: 1,650.",
    5: "Operating income: 980. Net income: 612. Diluted EPS: 2.31.",
    6: "Consolidated balance sheet (in millions of USD). Total assets: 9,800. "
       "Total liabilities: 5,300. Total equity: 4,500.",
    7: "Notes: revenue recognition policy.",
}

TREE: dict = {
    "node_id": "0000", "title": "ACME Annual Report 2025", "start_index": 1, "end_index": 7,
    "summary": "Годовой отчёт", "nodes": [
        {"node_id": "0001", "title": "Overview", "start_index": 1, "end_index": 3,
         "summary": "Письмо акционерам, бизнес, риски", "nodes": []},
        {"node_id": "0002", "title": "Financial statements", "start_index": 4, "end_index": 6,
         "summary": "Отчётность", "nodes": [
             {"node_id": "0021", "title": "Statement of operations", "start_index": 4, "end_index": 5,
              "summary": "Выручка, операционная и чистая прибыль, EPS", "nodes": []},
             {"node_id": "0022", "title": "Balance sheet", "start_index": 6, "end_index": 6,
              "summary": "Активы, обязательства, капитал", "nodes": []},
         ]},
        {"node_id": "0003", "title": "Notes", "start_index": 7, "end_index": 7,
         "summary": "Учётная политика", "nodes": []},
    ],
}


def find_node(tree: dict, node_id: str) -> dict | None:
    if tree["node_id"] == node_id:
        return tree
    for child in tree["nodes"]:
        if (hit := find_node(child, node_id)) is not None:
            return hit
    return None


def outline(tree: dict, depth: int = 0) -> str:
    """То, что видит LLM: заголовки + summary + диапазоны страниц, без текста страниц."""
    line = f"{'  ' * depth}[{tree['node_id']}] {tree['title']} (p.{tree['start_index']}-{tree['end_index']}): {tree['summary']}"
    return "\n".join([line] + [outline(c, depth + 1) for c in tree["nodes"]])


# ---------------------------------------------------------------------------
# 2. SGR-схемы: структура рассуждения, а не только ответа
# ---------------------------------------------------------------------------
class Evidence(BaseModel):
    metric: str
    value: Decimal
    unit: Literal["USD"]
    scale: Literal[1, 1_000, 1_000_000, 1_000_000_000]
    page: int
    quote: str


class SGRStep(BaseModel):
    target_metrics: list[str] = Field(description="Что ещё нужно найти")
    reasoning: str = Field(description="Коротко: почему этот шаг")
    selected_nodes: list[str] = Field(default_factory=list)
    pages_to_read: list[int] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    next_action: Literal["select_nodes", "read_pages", "extract", "finish"]


class LLM(Protocol):
    def step(self, state: "AgentState") -> SGRStep: ...


class AgentState(BaseModel):
    question: str
    targets: list[str]
    outline: str
    selected_nodes: list[str] = Field(default_factory=list)
    read: dict[int, str] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    trace: list[SGRStep] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# 3. Заглушка "LLM": правила вместо модели (детерминированно, офлайн)
# ---------------------------------------------------------------------------
import re  # noqa: E402

KEYWORDS = {
    "revenue": ("Revenue", "Выручка"),
    "net_income": ("Net income", "чистая прибыль"),
    "total_assets": ("Total assets", "Активы"),
    "total_liabilities": ("Total liabilities", "обязательства"),
    "total_equity": ("Total equity", "капитал"),
}
SCALE_RE = re.compile(r"in (millions|thousands|billions) of USD", re.I)
SCALES = {"thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}


class RuleBasedLLM:
    def step(self, s: AgentState) -> SGRStep:
        missing = [t for t in s.targets if t not in {e.metric for e in s.evidence}]
        if not missing:
            return SGRStep(target_metrics=[], reasoning="Все метрики найдены", next_action="finish")

        if not s.selected_nodes:
            # "читаем" оглавление: выбираем листья, в summary которых есть нужные слова
            nodes = []
            for node_id, rest in re.findall(r"\[(\d{4})\] (.*)", s.outline):
                summary = rest.split(":", 1)[-1]
                if any(KEYWORDS[m][1].lower() in summary.lower() for m in missing):
                    nodes.append(node_id)
            return SGRStep(target_metrics=missing, reasoning="Выбираю разделы по summary",
                           selected_nodes=nodes, next_action="select_nodes")

        unread = []
        for node_id in s.selected_nodes:
            n = find_node(TREE, node_id)
            unread += [p for p in range(n["start_index"], n["end_index"] + 1) if p not in s.read]
        if unread:
            return SGRStep(target_metrics=missing, reasoning="Читаю страницы выбранных разделов",
                           pages_to_read=unread, next_action="read_pages")

        evidence = []
        scale = 1
        for page, text in sorted(s.read.items()):
            if m := SCALE_RE.search(text):
                scale = SCALES[m.group(1).lower()]
            for metric in missing:
                label = KEYWORDS[metric][0]
                if m := re.search(rf"{label}: ([\d,]+(?:\.\d+)?)", text):
                    evidence.append(Evidence(metric=metric, value=Decimal(m.group(1).replace(",", "")),
                                             unit="USD", scale=scale, page=page, quote=m.group(0)))
        return SGRStep(target_metrics=missing, reasoning="Извлекаю числа с цитатами",
                       evidence=evidence, next_action="extract")


# ---------------------------------------------------------------------------
# 4. Оркестратор: исполняет next_action, LLM никогда не трогает данные напрямую
# ---------------------------------------------------------------------------
def run(question: str, targets: list[str], llm: LLM, max_steps: int = 10) -> AgentState:
    state = AgentState(question=question, targets=targets, outline=outline(TREE))
    for _ in range(max_steps):
        step = llm.step(state)
        state.trace.append(step)
        match step.next_action:
            case "select_nodes":
                state.selected_nodes = [n for n in step.selected_nodes if find_node(TREE, n)]
            case "read_pages":
                for p in step.pages_to_read:
                    if p in PAGES:
                        state.read[p] = PAGES[p]
            case "extract":
                # не доверяем: цитата обязана реально быть на указанной странице
                for e in step.evidence:
                    if e.quote in state.read.get(e.page, ""):
                        state.evidence.append(e)
            case "finish":
                return state
    raise RuntimeError("Агент не уложился в лимит шагов")


def absolute(e: Evidence) -> Decimal:
    return e.value * e.scale


def check_balance_sheet(ev: dict[str, Evidence], tolerance: Decimal = Decimal("0.005")) -> bool:
    """Детерминированная проверка: Активы = Обязательства + Капитал (с допуском на округление)."""
    a = absolute(ev["total_assets"])
    le = absolute(ev["total_liabilities"]) + absolute(ev["total_equity"])
    return abs(a - le) <= a * tolerance


if __name__ == "__main__":
    print(outline(TREE), "\n")
    targets = ["revenue", "net_income", "total_assets", "total_liabilities", "total_equity"]
    st = run("Выручка, чистая прибыль и баланс ACME за 2025", targets, RuleBasedLLM())
    for i, s in enumerate(st.trace, 1):
        print(f"step {i}: {s.next_action:12} nodes={s.selected_nodes} pages={s.pages_to_read}")
    ev = {e.metric: e for e in st.evidence}
    for m in targets:
        e = ev[m]
        print(f"{m:18} = {absolute(e):>16,} USD  (p.{e.page}: «{e.quote}»)")
    margin = absolute(ev["net_income"]) / absolute(ev["revenue"])
    print(f"net margin = {margin:.2%}  (считает Python, не LLM)")
    print("balance sheet identity:", check_balance_sheet(ev))
