import html
import re
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def plain(text):
    """Escape untrusted Markdown/HTML; sources cannot inject UI links or images."""
    return re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", html.escape(str(text))).replace("\n", " ")


def render_report(state, mode):
    sources = {s["id"]: s for s in state.get("sources", [])}
    verified = state.get("verified", [])
    lines = [
        "# Research report",
        "",
        f"**Mode:** {mode}. Evidence checks establish quote presence, not factual truth.",
        "",
        "## Executive summary",
        f"Collected {len(sources)} unique source(s); {len(verified)} quote-supported finding(s).",
        "",
        "## Research objectives",
        plain(state["question"]),
        "",
    ]
    lines.extend(f"- {plain(t)}" for t in state.get("plan", {}).get("subtasks", []))
    lines.extend(["", "## Key findings"])
    for claim in verified:
        # Only the checked quote is promoted as evidence. Model paraphrases are not silently certified.
        lines += [f"- **{plain(claim['theme'])}:** {plain(claim['quote'])} [{claim['source_id']}] "]
    if not verified:
        lines.append("No supported findings. Do not use this report to draw factual conclusions.")
    lines.extend(
        [
            "",
            "## Comparative analysis",
            "| Source | Quote-supported findings | Date |",
            "|---|---:|---|",
        ]
    )
    for sid, source in sources.items():
        lines.append(
            f"| {plain(source['title'])} [{sid}] | {sum(c['source_id'] == sid for c in verified)} | {source.get('publication_date') or 'Unknown'} |"
        )
    lines.extend(["", "### Analyst observations (not independently verified)"])
    lines.extend(f"- {plain(o)}" for o in state.get("observations", []))
    lines.extend(
        [
            "",
            "## Evidence and citations",
            "Every finding above includes an exact quote matched against the stored extracted document. Multiple sources can share a publisher; duplication checks do not prove independence.",
            "",
            "## Limitations and unanswered questions",
        ]
    )
    limitations = [
        "Quote matching checks citation integrity, not entailment, truth, completeness or publisher reliability.",
        "Publication dates may be missing. No automatic freshness guarantee.",
        "Retrieved material is untrusted; no document can grant tool permissions.",
    ]
    if mode == "corpus":
        limitations.append(
            "Corpus mode covers only two revision-pinned OWASP security guides; it cannot research arbitrary topics or current events."
        )
    limitations += state.get("gaps", [])
    limitations += [f"Tool issue: {e}" for e in state.get("errors", [])]
    if state.get("rejected"):
        limitations.append(
            f"{len(state['rejected'])} proposed claim(s) failed evidence checks and were excluded."
        )
    lines.extend(f"- {plain(x)}" for x in dict.fromkeys(limitations))
    lines.extend(
        [
            "",
            "## Conclusion",
            "Use the quoted evidence within the documented source scope. Unanswered questions require additional research; absence of evidence is not evidence of absence.",
            "",
            "## Reference list",
        ]
    )
    for sid, source in sources.items():
        lines.append(
            f"- [{sid}] {plain(source['title'])} — <{source['url']}>. Published: {source.get('publication_date') or 'unknown'}; retrieved: {source['retrieved_at']}."
        )
        lines.extend(f"  - {plain(n)}" for n in source["quality_notes"])
    return "\n".join(lines)


def export_pdf(markdown):
    output = BytesIO()
    doc = SimpleDocTemplate(output, title="Research report")
    styles = getSampleStyleSheet()
    styles["BodyText"].textColor = colors.HexColor("#172b3a")
    flow = []
    for line in markdown.splitlines():
        style = (
            styles["Heading1"]
            if line.startswith("# ")
            else styles["Heading2"]
            if line.startswith("## ")
            else styles["BodyText"]
        )
        # No document-provided HTML or external resources interpreted by reportlab.
        flow.append(Paragraph(html.escape(line.lstrip("# ")), style))
        flow.append(Spacer(1, 5))
    doc.build(flow)
    return output.getvalue()
