# Local testing checkpoint — Windows PowerShell

No final deployment is performed or authorized. These commands run locally.
Use Python **3.11**, Git, and either Docker Desktop (for PostgreSQL) or an existing
PostgreSQL 16 installation. Run commands from the repository root.

## 1. Get this implementation and install

```powershell
git clone --branch arena/2dfb30ce-agentic-ai https://github.com/Sairaj-Shetty/agentic-ai-.git
Set-Location agentic-ai-
py -3.11 -m venv .venv
# Activation is optional: every command below uses the explicit Python executable.
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
Copy-Item .env.example .env
notepad .env
```

If the repository already exists, use your existing checkout of the implementation
branch and pull its latest changes; do not overwrite an existing `.env`.
The editable install is intentional: run from the checkout because the offline
corpus and Streamlit script are repository assets, not embedded wheel resources.

## 2. Database

### Recommended: local PostgreSQL 16 via Docker Desktop

The following password is **local development only**, not a production secret.

```powershell
docker run --name research-postgres -e POSTGRES_USER=research -e POSTGRES_PASSWORD=research -e POSTGRES_DB=research -p 127.0.0.1:5432:5432 -v research-pgdata:/var/lib/postgresql/data -d postgres:16
docker exec research-postgres pg_isready -U research -d research
# If not ready, wait a few seconds and run pg_isready again.
```

For an existing container use `docker start research-postgres` instead of running
the create command again. Do not remove the named volume if you need your data.

Set in `.env`:

```dotenv
RESEARCH_MODE=corpus
DATABASE_URL=postgresql+psycopg://research:research@localhost:5432/research
CHECKPOINT_PATH=data/checkpoints.db
REQUESTS_PER_MINUTE=120
```

If using installed PostgreSQL instead of Docker, create a role/database with your
own password using pgAdmin or `psql`, then use those credentials in `DATABASE_URL`.

### Optional immediate smoke test without PostgreSQL

Set `DATABASE_URL=sqlite:///data/research.db`. This exercises the full graph/API/UI
but **does not validate PostgreSQL integration**. Do the PostgreSQL check before
calling the database acceptance test complete.

### Apply migrations

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
```

## 3. Required keys

**Corpus mode:** none. `OPENAI_API_KEY` and `TAVILY_API_KEY` can stay empty.

**Live mode:** edit `.env` to set `RESEARCH_MODE=live`, `OPENAI_API_KEY`,
`TAVILY_API_KEY`, and an available `OPENAI_MODEL`. Never paste real keys into
issues, screenshots or Git. Restart both processes after editing the file.
Optionally set `API_KEY` to a random local shared key; Streamlit reads the same
file and attaches it server-side. No user accounts are implemented.

## 4. Backend — PowerShell terminal A

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --workers 1
```

Leave running. One backend process is required for the local scheduler/checkpoint
model. Avoid `--reload` during crash-recovery testing because reload starts/stops
workers and can repeat read-only calls. Backend: `http://localhost:8000/health`.

## 5. Frontend — PowerShell terminal B, same repository directory

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui/streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Open `http://localhost:8501`. The frontend calls FastAPI server-side using
`API_BASE_URL`; no browser JavaScript calls a backend `localhost` endpoint.

## 6. Automated tests — PowerShell terminal C

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app ui tests scripts
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/evaluate.py
```

Tests default to isolated temporary SQLite even if `.env` targets PostgreSQL.
For PostgreSQL tests create a **separate disposable database**:

```powershell
docker exec research-postgres createdb -U research research_test
$env:TEST_DATABASE_URL = 'postgresql+psycopg://research:research@localhost:5432/research_test'
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:TEST_DATABASE_URL
```

**Never point `TEST_DATABASE_URL` at a database with data to keep. Tests drop and
recreate application tables.** Do not run these destructive tests against the
running backend's database. If `research_test` already exists, skip `createdb`.

## 7. Manual end-to-end acceptance checklist

- [ ] `/health` returns `ok` and the expected mode. `/settings` shows no secrets.
- [ ] In **New Research**, submit: “Compare SSRF and prompt injection defenses for
      an AI research assistant.” A real task ID appears.
- [ ] **Live Execution Progress** shows actual persisted agent/tool events,
      attempts, iteration count and source count. Small offline tasks may finish
      before the first refresh; the trace still contains every completed step.
- [ ] **Reports** contains all required sections and quote-linked findings.
- [ ] **Source Explorer** shows OWASP revision URLs, title, domain, unknown dates,
      retrieval timestamps, stored text and quality warnings.
- [ ] Open each cited source; compare report quotes with stored extracted content.
- [ ] Download Markdown and PDF; both open. Check non-ASCII font limitations.
- [ ] **Workspace** → submit a follow-up; parent and child share a session while
      retaining separate reports. Compare them and inspect source overlap.
- [ ] **History** persists after stopping/restarting both processes.
- [ ] Ask a renewable-energy-storage question in corpus mode: report must disclose
      insufficient evidence, never invent energy facts or sources.
- [ ] With valid live keys/network, repeat the renewable-energy question in live
      mode; inspect actual Tavily/retrieval events, accessible sources and gaps.
- [ ] Incorrect live credentials cause bounded retries and explicit tool issues,
      not a fake successful report. Restore valid keys afterward.
- [ ] For an actual mid-run interruption, use live mode and stop the backend
      during a longer run. Restart without deleting the DB or checkpoint file;
      queued/running work resumes. Read-only calls in the interrupted node may
      repeat. Automated checkpoint recovery tests cover the offline equivalent.
- [ ] Invalid short requests return 422. Incorrect shared key returns 401.
      Rate-limit bursts return 429. Keep test keys out of logs and screenshots.
- [ ] PostgreSQL acceptance: tests pass against the disposable DB and the normal
      UI workflow persists data in the configured non-test PostgreSQL database.

Record any errors, terminal output (with secrets redacted), Python version,
research mode and failing command. Report them for fixes before deployment.

## Troubleshooting

- `ModuleNotFoundError`: use `.venv\Scripts\python.exe`, install from the repo root.
- `relation tasks does not exist`: run migrations against the same `DATABASE_URL`.
- Connection refused: PostgreSQL/backend not running, wrong port or URL.
- Missing live keys: set both keys in `.env`; OS environment can override the file.
- UI request failed: inspect backend availability/key and wait after a 429.
- Port busy: stop the old local process or change both backend port and API URL.
- Source blocked: inspect trace; no access bypass is attempted. Check allowed
  outbound destinations and try another legitimate source or question.

Final deployment remains gated on the exact explicit approval:
`APPROVED — START FINAL DEPLOYMENT.`
