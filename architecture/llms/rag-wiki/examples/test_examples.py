from decimal import Decimal

from pageindex_sgr import (
    PAGES, TREE, Evidence, RuleBasedLLM, SGRStep, absolute, check_balance_sheet, run,
)
from rrf import BM25, CORPUS, hybrid, rrf

TARGETS = ["revenue", "net_income", "total_assets", "total_liabilities", "total_equity"]


# ---------------- RRF / BM25 ----------------
def test_rrf_formula():
    fused = dict(rrf([["a", "b"], ["b", "c"]], k=60))
    assert fused["b"] == 1 / 62 + 1 / 61
    assert fused["a"] == 1 / 61
    assert max(fused, key=fused.get) == "b"  # документ, высокий в обоих списках, побеждает


def test_bm25_exact_terms():
    assert BM25(CORPUS).rank("net income")[0] == "10k-netincome"


def test_hybrid_combines_lexical_and_semantic():
    ranked = [d for d, _ in hybrid("revenue growth")]
    assert ranked[0] == "10k-revenue"  # высоко в обоих
    assert "ifrs-revenue" in ranked  # нашёлся только благодаря dense (русский текст)
    assert "ifrs-revenue" not in BM25(CORPUS).rank("revenue growth")


# ---------------- PageIndex + SGR ----------------
def test_agent_navigates_tree_and_cites_pages():
    st = run("q", TARGETS, RuleBasedLLM())
    actions = [s.next_action for s in st.trace]
    assert actions == ["select_nodes", "read_pages", "extract", "finish"]
    assert set(st.trace[0].selected_nodes) == {"0021", "0022"}
    assert set(st.read) == {4, 5, 6}  # прочитаны только нужные страницы, не весь документ
    ev = {e.metric: e for e in st.evidence}
    assert absolute(ev["revenue"]) == Decimal(4_210_000_000)
    assert ev["net_income"].page == 5
    assert check_balance_sheet(ev)


def test_orchestrator_rejects_fabricated_quote():
    class LyingLLM(RuleBasedLLM):
        def step(self, s):
            step = super().step(s)
            if step.next_action == "extract":
                step.evidence.append(Evidence(metric="revenue", value=Decimal(9999), unit="USD",
                                              scale=1_000_000, page=4, quote="Revenue: 9,999"))
            return step

    st = run("q", ["revenue"], LyingLLM())
    assert [absolute(e) for e in st.evidence if e.metric == "revenue"] == [Decimal(4_210_000_000)]


def test_balance_sheet_check_catches_bad_numbers():
    def ev(metric, value):
        return Evidence(metric=metric, value=Decimal(value), unit="USD", scale=1_000_000, page=6, quote="")

    bad = {"total_assets": ev("total_assets", 9800), "total_liabilities": ev("total_liabilities", 5300),
           "total_equity": ev("total_equity", 3500)}
    assert not check_balance_sheet(bad)


def test_sgr_schema_is_json_schema_for_llm():
    schema = SGRStep.model_json_schema()
    assert schema["properties"]["next_action"]["enum"] == ["select_nodes", "read_pages", "extract", "finish"]
    assert PAGES and TREE["nodes"]
