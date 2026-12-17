"""Reproducible offline evaluation; no API keys or network calls."""

import json
import re
import sys
from pathlib import Path

# Support `python scripts/evaluate.py` from a repository checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings
from app.tools import CorpusTools, ToolError
from app.workflow import Workflow


class FailedSearch(CorpusTools):
    def search(self, request):
        raise ToolError("Controlled evaluation outage")


def main():
    config = Settings(_env_file=None, research_mode="corpus")
    scenarios = [
        (
            "security_comparison",
            "Compare SSRF and prompt injection defenses in research assistants",
            None,
            "evidence_found",
        ),
        (
            "ssrf",
            "Explain SSRF defenses including DNS rebinding and IP validation",
            None,
            "evidence_found",
        ),
        (
            "out_of_scope",
            "Compare lithium battery energy density and sodium ion manufacturing costs",
            None,
            "insufficient_evidence",
        ),
        (
            "search_outage",
            "Research SSRF defenses for research assistants",
            FailedSearch(),
            "insufficient_evidence",
        ),
    ]
    rows = []
    for name, question, tools, expected in scenarios:
        result = Workflow(config, tools=tools).graph.invoke({"question": question})
        sources = {s["id"]: s for s in result["sources"]}
        citations = re.findall(r"\[(S[0-9a-f]+)\]", result["report"])
        valid = sum(sid in sources for sid in citations)
        quote_checks = [
            c["source_id"] in sources and c["quote"] in sources[c["source_id"]]["content"]
            for c in result["verified"]
        ]
        rows.append(
            {
                "scenario": name,
                "completed": bool(result["report"]),
                "expected_outcome": expected,
                "outcome_correct": result["metrics"]["outcome"] == expected,
                "rendered_citations": len(citations),
                "valid_citations": valid,
                "quotes_checked": len(quote_checks),
                "quotes_matched": sum(quote_checks),
                **result["metrics"],
            }
        )
        if name == "security_comparison":
            Path("docs/example-report.md").write_text(result["report"], encoding="utf-8")
    total_citations = sum(r["rendered_citations"] for r in rows)
    summary = {
        "mode": "corpus",
        "scenarios": len(rows),
        "task_completion_rate": sum(r["completed"] for r in rows) / len(rows),
        "expected_outcome_accuracy": sum(r["outcome_correct"] for r in rows) / len(rows),
        "citation_validity": sum(r["valid_citations"] for r in rows) / total_citations
        if total_citations
        else None,
        "unsupported_claim_rate": None,
        "note": "Offline controlled scenarios only. Citation validity means ID resolves to retrieved material; exact quote matching is checked separately. No factual truth labels or live performance claims.",
        "results": rows,
    }
    Path("docs/evaluation.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if not all(r["completed"] and r["outcome_correct"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
