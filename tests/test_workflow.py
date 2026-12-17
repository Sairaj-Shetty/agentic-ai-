import re
import sqlite3

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver

from app.intelligence import CorpusIntelligence
from app.schemas import Analysis, Claim, SearchHit
from app.tools import CorpusTools, SearchInput, ToolError, build_source, canonical_url
from app.workflow import Workflow, verify_claims

QUESTION = "Compare SSRF and prompt injection defenses for a research assistant"


def test_planning():
    plan = CorpusIntelligence().plan(QUESTION, "")
    assert len(plan.subtasks) == 3
    assert plan.queries == [QUESTION]


def test_real_corpus_tools():
    tools = CorpusTools()
    hits = tools.search(SearchInput(query=QUESTION))
    assert len(hits) == 2
    source = tools.retrieve(hits[0])
    assert source.domain == "github.com"
    assert "OWASP" in source.content
    assert source.publication_date is None
    assert source.retrieved_at
    with pytest.raises(ToolError):
        tools.retrieve(SearchHit(title="invented", url="https://example.org/fake"))


def test_graph_and_citations(config):
    result = Workflow(config).graph.invoke({"question": QUESTION})
    assert result["iteration"] == 1
    agents = [e["agent"] for e in result["trace"] if e["status"] == "running"]
    assert agents == ["plan", "search", "analyze", "verify", "gaps", "report"]
    assert result["verified"]
    sources = {s["id"]: s for s in result["sources"]}
    for c in result["verified"]:
        assert c["quote"] in sources[c["source_id"]]["content"]
        assert f"[{c['source_id']}]" in result["report"]
    citations = set(re.findall(r"\[(S[0-9a-f]+)\]", result["report"]))
    assert citations == set(sources)
    assert "## Conclusion" in result["report"]
    assert result["metrics"]["unsupported_claim_rate"] is None


def test_verification_rejects_fabricated_quotes_and_ids():
    source = build_source(
        "Guide",
        "https://example.org/guide",
        "This is a sufficiently long factual passage for exact quotation checking.",
    ).model_dump(mode="json")
    good = Claim(
        text=source["content"], quote=source["content"], source_id=source["id"]
    ).model_dump()
    accepted, rejected = verify_claims(
        [
            good,
            {**good, "source_id": "made-up"},
            {**good, "quote": "Fabricated quotation not in the source text at all."},
            {**good, "kind": "interpretation"},
        ],
        [source],
    )
    assert accepted == [good]
    assert len(rejected) == 3


def test_canonical_deduplication():
    assert canonical_url("https://EXAMPLE.org/a/?utm_source=x&b=2#t") == "https://example.org/a?b=2"


def test_duplicates_by_url_and_content(config):
    class DuplicateTools(CorpusTools):
        def search(self, request):
            first = super().search(request)[0]
            return [first, first, SearchHit(title="Mirror", url="https://example.org/mirror")]

        def retrieve(self, hit):
            source = super().retrieve(super().search(SearchInput(query=QUESTION))[0])
            if "example.org" in str(hit.url):
                source = build_source("Mirror", str(hit.url), source.content)
            return source

    state = Workflow(config, tools=DuplicateTools()).graph.invoke({"question": QUESTION})
    assert len(state["sources"]) == 1
    assert sum(e["tool"] == "deduplicate" for e in state["trace"]) == 2


def test_search_failures_retry_and_no_infinite_loop(config):
    class BrokenTools(CorpusTools):
        count = 0

        def search(self, request):
            self.count += 1
            raise ToolError("API unavailable")

    tools = BrokenTools()
    state = Workflow(config, tools=tools).graph.invoke({"question": QUESTION})
    assert state["iteration"] <= config.max_iterations
    assert tools.count <= config.max_queries * config.max_iterations * 2
    assert len([e for e in state["trace"] if e["tool"] == "web_search" and e["attempt"] == 2]) >= 1
    assert state["verified"] == []
    assert "No supported findings" in state["report"]
    assert state["metrics"]["tool_failure_rate"] > 0


def test_conditional_additional_research(config):
    class GapIntelligence(CorpusIntelligence):
        def analyze(self, question, sources, previous_gaps):
            result = super().analyze(question, sources, previous_gaps)
            result.gaps = ["prompt injection control independent evidence"]
            return result

    state = Workflow(config, intelligence=GapIntelligence()).graph.invoke({"question": QUESTION})
    assert state["iteration"] == 2
    assert state["gaps"]  # stop on exhausted query, not a fabricated resolution


def test_max_iterations(config):
    config.max_iterations = 2

    class NewGaps(CorpusIntelligence):
        n = 0

        def analyze(self, *args):
            self.n += 1
            return Analysis(gaps=[f"new missing evidence query {self.n}"])

    state = Workflow(config, intelligence=NewGaps()).graph.invoke({"question": QUESTION})
    assert state["iteration"] == 2
    assert state["metrics"]["outcome"] == "insufficient_evidence"


def test_llm_failure_falls_back_safely(config):
    class BrokenIntelligence:
        def plan(self, *args):
            raise ValueError("bad schema")

        def analyze(self, *args):
            raise ValueError("bad schema")

    state = Workflow(config, intelligence=BrokenIntelligence()).graph.invoke({"question": QUESTION})
    assert state["report"]
    assert not state["verified"]
    assert any("structured_plan" in e for e in state["errors"])


def test_checkpoint_resume_skips_completed_tools(config, tmp_path):
    with sqlite3.connect(tmp_path / "check.db", check_same_thread=False) as conn:
        saver = SqliteSaver(conn)
        graph = Workflow(config, saver=saver).graph
        run = {"configurable": {"thread_id": "test"}}
        # Simulate a process stopping at a persisted superstep boundary.
        stream = graph.stream({"question": QUESTION}, run, stream_mode="updates")
        assert "plan" in next(stream)
        assert "search" in next(stream)
        stream.close()
        before = graph.get_state(run)
        assert before.values["sources"]
        graph2 = Workflow(config, saver=saver).graph
        result = graph2.invoke(None, run)
        assert result["report"]
        assert result["iteration"] == 1
        assert sum(e["tool"] == "web_search" for e in result["trace"]) == 1


def test_route_source_limit(config):
    config.max_sources = 1
    state = {"gaps": ["missing"], "iteration": 1, "sources": [{}], "queries_done": []}
    assert Workflow(config).route(state) == "report"
