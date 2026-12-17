# Tests and measured evaluation

Initial local run: Python 3.11/Linux, **39 tests passed**. This statement refers
to executed local tests, not an assumed GitHub Actions status. Live providers are
mocked. PostgreSQL DDL generation and migration consistency were checked locally;
PostgreSQL runtime and Windows execution are separate CI/manual checks.

`python scripts/evaluate.py` runs the same graph in corpus mode on four controlled
scenarios and writes [evaluation.json](evaluation.json), plus the successful
comparison's [example report](example-report.md). Latency is observed execution
time on the current machine, not a benchmark guarantee; reruns overwrite values.

| Scenario | Expected result | Observed outcome |
|---|---|---|
| SSRF / prompt-injection comparison | Evidence found | Evidence found |
| SSRF/DNS validation | Evidence found | Evidence found |
| Battery technology outside corpus scope | Insufficient evidence | Insufficient evidence |
| Controlled search outage | Insufficient evidence with errors | Insufficient evidence with errors |

Measured on the initial four-scenario run:

- Task completion: **4/4** produced a report (including explicit insufficiency).
- Expected outcome accuracy: **4/4** in this small controlled set.
- Rendered citation ID validity: **24/24** resolved to retrieved material.
- Accepted quote matches: **12/12** occurred verbatim in stored source content.
- Source retrieval success: **100%** for scenarios with retrieval attempts;
  **not applicable** when the search outage produced no candidates.
- Tool failure rate: **0%** in the first three scenarios; **66.7%** across all
  instrumented provider/LLM tool attempts in the controlled search outage.
- Observed scenario latencies on the initial run: approximately **0.013–0.307s**.
- Unsupported **factual** claim rate: **not measured** (`null`); there are no
  human-labeled truth/entailment annotations. Proposed-claim rejection rate is
  reported separately and must not be substituted for factual error rate.

A reference to an irrelevant but retrieved source still passes citation-ID
validity; that metric alone is insufficient. The out-of-scope test intentionally
exercises relevance rejection and must not be called successful energy research.
The runtime metric `citation_validity` is defined only for accepted evidence and
is `null` if no accepted findings exist. Evaluation additionally counts every
rendered citation ID, including reference-list/source-table entries.

## Automated coverage

- Structured planning and separate live structured-call adapter tests.
- Actual LangGraph node order, conditional loops, novelty/source/iteration bounds.
- Tool schemas, corpus retrieval, provider mock, HTML metadata and PDF extraction.
- Failures, invalid sources, duplicate URLs/content, unsupported quotes and IDs.
- Checkpoint recreation/resume and queued-task startup recovery.
- Markdown/PDF report generation, citation correctness and unsafe Markdown escape.
- Full FastAPI start/status/history/traces/sources/results/follow-up/compare/exports.
- All seven Streamlit pages render using Streamlit AppTest and a controlled API fixture.
- Validation, shared-key protection, rate limiting, body size, missing live keys.
- Private/reserved/mixed DNS targets, redirect-to-private rejection and fetch size.

Tests establish behavior for the tested cases, not absence of vulnerabilities.
No real API completion rate, live latency, publisher truth accuracy, or production
scale claim is made. Broader evaluation needs human-labeled multi-domain questions,
independent source assessments, API-cost measurement and real provider runs.
