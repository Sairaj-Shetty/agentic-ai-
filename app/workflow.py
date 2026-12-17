import logging
import re
import time

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app.intelligence import CorpusIntelligence, LiveIntelligence
from app.reporting import render_report
from app.schemas import ResearchState, Trace
from app.tools import CorpusTools, LiveTools, SearchInput, canonical_url

log = logging.getLogger(__name__)


def verify_claims(claims, sources, question=""):
    terms = set(re.findall(r"[a-z]{4,}", question.lower())) - {
        "research",
        "compare",
        "about",
        "what",
        "with",
        "current",
        "report",
        "findings",
        "sources",
    }
    by_id = {s["id"]: s for s in sources}
    accepted, rejected = [], []
    for claim in claims:
        source = by_id.get(claim["source_id"])
        reason = None
        if source is None:
            reason = "Unknown source ID"
        elif terms and not terms.intersection(
            re.findall(r"[a-z]{4,}", (source["title"] + " " + claim["quote"]).lower())
        ):
            reason = "No basic topical overlap with research question"
        elif claim.get("kind") != "evidence":
            reason = "Interpretation is not verified evidence"
        elif len(claim["quote"].strip()) < 25 or claim["quote"] not in source["content"]:
            reason = "Quote not present verbatim in retrieved content"
        elif not set(claim["text"].lower().split()) & set(source["content"].lower().split()):
            reason = "No lexical relevance to source"
        if reason:
            rejected.append({**claim, "reason": reason})
        else:
            accepted.append(claim)
    return accepted, rejected


class Workflow:
    def __init__(self, config, saver=None, persist=None, tools=None, intelligence=None):
        self.config = config
        self.tools = tools or (
            CorpusTools() if config.research_mode == "corpus" else LiveTools(config.tavily_api_key)
        )
        self.intelligence = intelligence or (
            CorpusIntelligence() if config.research_mode == "corpus" else LiveIntelligence(config)
        )
        self.persist = persist or (lambda state: None)
        builder = StateGraph(ResearchState)
        for name, node in [
            ("plan", self.plan),
            ("search", self.search),
            ("analyze", self.analyze),
            ("verify", self.verify),
            ("gaps", self.gaps),
            ("report", self.report),
        ]:
            builder.add_node(
                name,
                self.wrap(name, node),
                retry_policy=RetryPolicy(max_attempts=2, initial_interval=0.2, retry_on=(OSError,)),
            )
        builder.add_edge(START, "plan")
        builder.add_edge("plan", "search")
        builder.add_edge("search", "analyze")
        builder.add_edge("analyze", "verify")
        builder.add_edge("verify", "gaps")
        builder.add_conditional_edges("gaps", self.route, {"search": "search", "report": "report"})
        builder.add_edge("report", END)
        self.graph = builder.compile(checkpointer=saver)

    def trace(self, state, agent, summary, tool=None, status="completed", attempt=1):
        state.setdefault("trace", []).append(
            Trace(
                agent=agent,
                tool=tool,
                status=status,
                summary=summary,
                iteration=state.get("iteration", 0),
                attempt=attempt,
            ).model_dump(mode="json")
        )

    def call(self, state, agent, tool, function, *args):
        for attempt in (1, 2):
            try:
                result = function(*args)
                self.trace(state, agent, "Validated tool response received", tool, attempt=attempt)
                return result
            except Exception as exc:
                log.warning("tool=%s attempt=%s error_type=%s", tool, attempt, type(exc).__name__)
                self.trace(
                    state,
                    agent,
                    f"Tool failed ({type(exc).__name__}); no credentials or remote payload logged",
                    tool,
                    "error",
                    attempt,
                )
                if attempt == 2:
                    state.setdefault("errors", []).append(
                        f"{tool} failed after 2 attempts ({type(exc).__name__})"
                    )
                else:
                    time.sleep(0.1)
        return None

    def wrap(self, name, node):
        def run(state):
            # Isolate mutations from a checkpointer's prior state object.
            import copy

            state = copy.deepcopy(state)
            self.trace(state, name, f"Starting {name}", status="running")
            self.persist(state)
            result = node(state)
            self.trace(
                result, name, f"Finished {name}; {len(result.get('sources', []))} sources available"
            )
            self.persist(result)
            return result

        return run

    def plan(self, state):
        plan = self.call(
            state,
            "planner",
            "structured_plan",
            self.intelligence.plan,
            state["question"],
            state.get("context", ""),
        )
        if plan is None:
            from app.schemas import Plan

            plan = Plan(
                objective=state["question"],
                subtasks=["Search original question", "Report evidence and limitations"],
                queries=[state["question"][:500]],
            )
        state["plan"] = plan.model_dump()
        state.setdefault("iteration", 0)
        state.setdefault("sources", [])
        state.setdefault("queries_done", [])
        state.setdefault("started_at", time.time())
        return state

    def search(self, state):
        state["iteration"] += 1
        queries = state["plan"]["queries"] if state["iteration"] == 1 else state.get("gaps", [])
        seen = {canonical_url(s["url"]) for s in state["sources"]}
        hashes = {s["content_hash"] for s in state["sources"]}
        for query in queries[: self.config.max_queries]:
            query = query[:500]
            if query in state["queries_done"] or len(state["sources"]) >= self.config.max_sources:
                continue
            state["queries_done"].append(query)
            hits = self.call(
                state, "research", "web_search", self.tools.search, SearchInput(query=query)
            )
            for hit in hits or []:
                if len(state["sources"]) >= self.config.max_sources:
                    break
                url = canonical_url(str(hit.url))
                if url in seen:
                    self.trace(state, "research", "Duplicate URL skipped", "deduplicate")
                    continue
                seen.add(url)
                source = self.call(state, "research", "retrieve_document", self.tools.retrieve, hit)
                if source is None:
                    continue
                if source.content_hash in hashes:
                    self.trace(state, "research", "Duplicate content skipped", "deduplicate")
                    continue
                hashes.add(source.content_hash)
                state["sources"].append(source.model_dump(mode="json"))
        return state

    def analyze(self, state):
        analysis = self.call(
            state,
            "analysis",
            "structured_analysis",
            self.intelligence.analyze,
            state["question"],
            state["sources"],
            state.get("gaps", []),
        )
        state["claims"] = [c.model_dump() for c in analysis.claims] if analysis else []
        state["gaps"] = (
            analysis.gaps if analysis else ["Analysis failed; no claims could be validated"]
        )
        state["observations"] = analysis.observations if analysis else []
        return state

    def verify(self, state):
        state["verified"], state["rejected"] = verify_claims(
            state["claims"], state["sources"], state["question"]
        )
        self.trace(
            state,
            "verification",
            f"{len(state['verified'])} quotes matched; {len(state['rejected'])} excluded",
            "evidence_check",
        )
        return state

    def gaps(self, state):
        if not state["verified"]:
            state["gaps"] = list(
                dict.fromkeys(state["gaps"] + [state["question"][:450] + " authoritative evidence"])
            )[:5]
        if state["rejected"]:
            state["gaps"] = list(
                dict.fromkeys(state["gaps"] + [state["question"][:450] + " corroborating sources"])
            )[:5]
        return state

    def route(self, state):
        if (
            state.get("gaps")
            and state["iteration"] < self.config.max_iterations
            and len(state["sources"]) < self.config.max_sources
        ):
            if any(
                q[:500] not in state["queries_done"]
                for q in state["gaps"][: self.config.max_queries]
            ):
                return "search"
        return "report"

    def report(self, state):
        state["report"] = render_report(state, self.config.research_mode)
        retrieval = [e for e in state.get("trace", []) if e["tool"] == "retrieve_document"]
        calls = [
            e
            for e in state.get("trace", [])
            if e["tool"] and e["tool"] not in {"deduplicate", "evidence_check"}
        ]
        nclaims = len(state.get("claims", []))
        source_map = {s["id"]: s for s in state.get("sources", [])}
        citations = re.findall(r"\[(S[0-9a-f]+)\]", state["report"])
        citation_checks = [sid in source_map for sid in citations]
        quote_checks = [
            c["source_id"] in source_map and c["quote"] in source_map[c["source_id"]]["content"]
            for c in state.get("verified", [])
        ]
        state["metrics"] = {
            "latency_seconds": round(time.time() - state["started_at"], 3),
            "source_retrieval_success": sum(e["status"] == "completed" for e in retrieval)
            / len(retrieval)
            if retrieval
            else None,
            "tool_failure_rate": sum(e["status"] == "error" for e in calls) / len(calls)
            if calls
            else None,
            "citation_validity": sum(citation_checks) / len(citation_checks)
            if state.get("verified") and citation_checks
            else None,
            "accepted_quote_match_rate": sum(quote_checks) / len(quote_checks)
            if quote_checks
            else None,
            "proposed_claim_rejection_rate": len(state["rejected"]) / nclaims if nclaims else None,
            "unsupported_claim_rate": None,  # Factual truth requires a labeled evaluation dataset.
            "iterations": state["iteration"],
            "sources": len(state["sources"]),
            "outcome": "evidence_found" if state.get("verified") else "insufficient_evidence",
        }
        self.trace(state, "report", "Rendered only exact quote-supported evidence", "render_report")
        return state
