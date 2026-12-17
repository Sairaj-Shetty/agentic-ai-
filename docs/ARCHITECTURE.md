# Architecture and engineering decisions

## Execution model

FastAPI validates a request and commits a queued `Task`. A single
`ThreadPoolExecutor` worker executes a compiled `StateGraph[ResearchState]`.
Application snapshots are persisted before and after each node, while
LangGraph's `SqliteSaver` checkpoints superstep state under `thread_id=task_id`.
The UI polls task status and execution events, not a simulated progress counter.

| Node | Decision/output | Failure behavior |
|---|---|---|
| plan | Pydantic objective, subtasks and bounded queries | Two attempts, then original-question fallback |
| search | Dispatch search and document tools; retain provenance | Two attempts per tool, record failure, continue |
| analyze | Typed claim/quote proposals, themes, observations, gaps | Two attempts, then no claims and explicit gap |
| verify | Resolve source IDs, exact quote presence, basic topic overlap, evidence/interpretation distinction | Reject unsupported proposals |
| gaps | Add missing-evidence queries | Stop if no novel query or budget exhausted |
| report | Deterministic structured Markdown from checked evidence | Unexpected exceptions mark task failed; checkpoint permits resume |

Logical agents are separate node implementations, not separate model personas
claiming to verify one another. **Tool calling is controlled application dispatch**:
the planner proposes queries in a validated schema; the research node invokes
actual provider/retrieval methods. The LLM cannot invoke arbitrary functions or
select new tool types. There is intentionally no unconstrained model tool loop.

`LiveIntelligence` makes separate structured OpenAI requests for planning and
analysis. Source text is JSON-delimited, explicitly untrusted, and cannot change
the fixed graph or tool registry. `CorpusIntelligence` is a labeled extractive
baseline. Tool outputs are Pydantic models, never printed pretend search events.

## Shared state

`app/schemas.py:ResearchState` contains question, parent-report context, plan,
sources, proposed/accepted/rejected claims, gaps, observations, query ledger,
iteration, trace events, errors, report and measured metrics. State is serialized
as dictionaries/JSON-compatible primitives. Concise event summaries contain
agent/tool/status/attempt/iteration/timestamp; no private reasoning is requested.

## Routing and budgets

Default: 3 research iterations, 3 queries per iteration, 8 retained sources.
Each provider/extraction/structured-LLM call has at most 2 attempts. Previously
issued queries are not repeated, and canonical URLs/content hashes deduplicate
sources. A source that failed in a prior iteration may be retried in a later
iteration if rediscovered, but the iteration/query/source budgets still apply.
LangGraph recursion limit is 50. Graph-level `OSError` retry handles transient
node/persistence failures; tool-specific retries are separately traced.

Missing evidence does not become resolved just because the budget ends. The
report retains unresolved gaps and distinguishes `insufficient_evidence` from
`evidence_found`. A completed task can have insufficient evidence.

## Verification is deliberately conservative

1. ID must resolve to a successfully retrieved stored source.
2. Quote must occur verbatim and meet a minimum length.
3. A lightweight lexical topic check rejects obvious irrelevant evidence.
4. Interpretations are not certified as evidence.
5. Only checked quotes are rendered as key findings; unchecked model paraphrases
   are never silently certified. Analysis observations remain explicitly unverified.

Source URL/hash deduplication does not establish source independence. Source
age and missing dates are flags, not factual judgments. There is no model
"confidence = verified" shortcut, and no claim of semantic entailment or truth.

## Memory, follow-ups and comparison

PostgreSQL stores sessions, task lineage, subtasks, source text/metadata, accepted
findings, reports, metrics and traces. Follow-ups create a new task in the same
session and give planning up to 6,000 characters of the previous report. Parent
sources are not automatically promoted as newly retrieved evidence; the child
researches again. Memory is task-based, not vector retrieval.

Comparison exposes both sets of checked findings, metrics and canonical URL
intersection/differences. It is structural, not automated truth adjudication.

## Recovery and consistency

At startup, queued/running database tasks are resubmitted. Failed tasks require
`POST /research/{id}/resume` after fixing the cause. Mode mismatches fail clearly.
A new graph with the same thread/checkpoint resumes from the saved superstep;
a completed graph checkpoint can finalize an interrupted database write.

External reads have **at-least-once**, not exactly-once semantics: a process crash
inside a node can repeat that node's read-only calls. Database snapshots are
idempotently replaced per task. PostgreSQL and checkpoint SQLite commits are
not a distributed transaction. Preserve both, restrict file permissions, and use
one backend worker. Do not run multiple replicas or `uvicorn --workers > 1`.

The queue admits at most 20 newly submitted pending tasks; one executes at a
time. Restart recovery can load all durable pending tasks. Production scheduling,
a durable distributed queue, per-user authorization and managed PostgreSQL graph
checkpoints are future work—not hidden behind fake abstractions.
