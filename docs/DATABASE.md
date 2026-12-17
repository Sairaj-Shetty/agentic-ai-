# Persistence schema

```mermaid
erDiagram
    sessions ||--o{ tasks : groups
    tasks o|--o{ tasks : continues
    tasks ||--o{ subtasks : plans
    tasks ||--o{ sources : retrieves
    tasks ||--o{ findings : accepts
    tasks ||--o| reports : produces
    tasks ||--o{ events : records
```

- `sessions`: UUID, creation timestamp. Local logical research session, not a user login.
- `tasks`: UUID, session FK, optional parent task FK, question, mode, status,
  timestamps, current JSON state, sanitized error. Indexed by session/status/date.
- `subtasks`: task FK and planned description. Composite string identity.
- `sources`: task FK, unique `(task_id, url)`, complete validated source JSON
  (title, URL, domain, optional date, retrieval timestamp, content, hash, flags).
- `findings`: task FK, quote/claim/theme/source-ID data for accepted findings.
  Citation ID is inside JSON and enforced by the verification layer, not a DB FK.
- `reports`: one per task, Markdown and measured metrics JSON.
- `events`: ordered task-scoped identities and event JSON. Execution metadata,
  not chain-of-thought.

`Task.state` is a materialized execution snapshot; child tables are normalized
query projections rewritten atomically on each snapshot. This intentionally
trades write amplification for clarity at portfolio scale. Source contents can
appear in checkpoints, snapshots and source rows; treat all stores as sensitive.
There is no deletion/retention endpoint yet. Back up and remove data deliberately.

## PostgreSQL setup and migrations

Set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/research` and run
`python -m alembic upgrade head` **before starting the API**. Tables are not
silently created at startup. PostgreSQL 16 is the CI target. For Supabase direct
connections, use its actual connection string with `?sslmode=require`; URL-encode
special password characters. Supabase JWT/user auth is not implemented.

Initial migration: `migrations/versions/b358b3262e1f_*.py`.
`schema-postgresql.sql` is actual Alembic offline-generated PostgreSQL DDL, not a
claim that a PostgreSQL runtime was available during the initial local run.

```bash
python -m alembic current
python -m alembic check
# Development only; destructive:
python -m alembic downgrade base
```

Default no-env SQLite fallback uses FK enforcement for local tests. It is not a
substitute for the PostgreSQL acceptance test. Graph checkpoint state lives in
`CHECKPOINT_PATH`, independent of `DATABASE_URL`. SQLite checkpoint files require
a persistent local filesystem; deleting them discards mid-graph recovery state.
