# Agentic AI Research Assistant

A Python research system with a **real, bounded LangGraph workflow**, read-only
search/retrieval tools, persistent task history, evidence checks, FastAPI, and a
seven-page Streamlit interface. Designed as a locally testable engineering
portfolio project—not a claim of autonomous fact-checking.

## What runs

- **Live mode:** OpenAI structured planning and analysis, Tavily search, safe HTTPS
  HTML/text/PDF retrieval, gap-driven additional research, and evidence-grounded
  report rendering. Requires credentials and network access.
- **Corpus mode (default):** the **same LangGraph** with deterministic extractive
  planning/analysis and two real, revision-pinned OWASP documents. No credentials
  or external calls. This is a reproducible baseline, **not an offline general LLM**.
- Quote verification checks that cited material was retrieved and exact quotes
  occur in stored content. It **does not prove truth, entailment or independence**.
  Model paraphrases are not promoted to verified facts; reports render checked
  quotations and label analyst observations separately.

```mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI]
    API --> Worker[Single local worker]
    Worker --> Graph[LangGraph state machine]
    Graph --> Tools[Bounded read-only tools]
    Tools --> Search[Tavily / local corpus]
    Tools --> Sources[HTTPS pages / PDF parser]
    Graph --> LLM[OpenAI / extractive baseline]
    Worker --> DB[(PostgreSQL task memory)]
    Graph --> CP[(SQLite graph checkpoints)]
```

```mermaid
flowchart TD
    START --> Plan
    Plan --> Search
    Search --> Analyze
    Analyze --> Verify
    Verify --> Gaps
    Gaps -->|New queries + evidence missing + within budget| Search
    Gaps -->|Satisfied or budget exhausted| Report
    Report --> END
```

## Quick start

Python **3.11**, Git, and PostgreSQL 16 recommended. Run from the repository root.
See [Windows PowerShell setup](docs/LOCAL_TESTING.md) for copy-paste commands,
database setup, startup instructions, and a manual acceptance checklist.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
python -m pip install -c constraints.txt -e '.[dev]'
cp .env.example .env
# Set DATABASE_URL for your PostgreSQL database in .env.
python -m alembic upgrade head
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --workers 1
# In another terminal, activate the environment and run:
python -m streamlit run ui/streamlit_app.py
```

For a zero-database-server smoke test only, set
`DATABASE_URL=sqlite:///data/research.db`. PostgreSQL is the intended application
database; SQLite is the local/test fallback. Both use the same SQLAlchemy models.
The checkpoint file is always separate and must be preserved for resumption.

Open `http://localhost:8501`. Choose **New Research** and try:

> Compare SSRF and prompt injection defenses for an AI research assistant.

The renewable-energy example requires **live mode**; corpus mode must disclose
insufficient evidence rather than invent a renewable-energy report.

## Interface and APIs

Pages: Research Workspace, New Research, Live Execution Progress, Research
Reports, Source Explorer, Research History, Settings. Progress polls real
persisted backend events. No chain-of-thought is stored or displayed.

REST includes starting/status/results/history/traces/sources, Markdown/PDF
exports, follow-up tasks, checkpoint resume, and structural report comparison.
OpenAPI: `http://localhost:8000/docs` (requires the configured API key if set).
See [API reference](docs/API.md).

## Test and evaluate

```bash
python -m pytest -q
python -m ruff check app ui tests scripts
python -m alembic check
python scripts/evaluate.py
```

[Measured evaluation](docs/EVALUATION.md) describes actual offline results and
what the metrics mean. [Sample report](docs/example-report.md) is generated from
real bundled OWASP text. Tests mock live providers; they never spend API credits.
GitHub Actions includes Ubuntu/Windows SQLite tests and a PostgreSQL 16 job.
A workflow definition is not itself evidence those jobs passed: inspect Actions.

## Engineering documentation

- [Architecture and decisions](docs/ARCHITECTURE.md)
- [Database schema](docs/DATABASE.md) · [PostgreSQL DDL](docs/schema-postgresql.sql)
- [API reference](docs/API.md)
- [Tools, permissions and security](docs/TOOLS_SECURITY.md)
- [Environment variables](docs/ENVIRONMENT.md)
- [Windows setup and testing checklist](docs/LOCAL_TESTING.md)
- [Evaluation protocol and results](docs/EVALUATION.md)
- [Corpus provenance and license](corpus/README.md)

## Honest boundaries

This is a **single-user, single-backend-process** application with a bounded local
worker, not a distributed production scheduler. A shared API key is optional for
localhost only; it is **not user authentication or tenant isolation**. No vector
database, model fine-tuning, arbitrary code execution, email, purchases, browser
agent, or deployment automation is included. Comparison currently contrasts
findings and source overlap, not a validated semantic contradiction solver.
PDF export uses built-in fonts and may not faithfully display all Unicode glyphs.

Live integrations need real credentials for a final acceptance test. Search
providers and publishers can deny access; blocked sources appear as tool errors,
never fabricated evidence. Research is read-only, so normal execution needs no
human approval. **No final deployment is authorized or performed by this project.**
