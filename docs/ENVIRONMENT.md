# Environment configuration

Copy `.env.example` to `.env`; never commit real keys. Start all commands from
the repository root so both backend and Streamlit can load the same file.

| Variable | Default without `.env` | Meaning |
|---|---|---|
| `RESEARCH_MODE` | `corpus` | `corpus` (offline baseline) or `live` |
| `DATABASE_URL` | `sqlite:///data/research.db` | PostgreSQL/Supabase SQLAlchemy connection URL; example file uses PostgreSQL |
| `CHECKPOINT_PATH` | `data/checkpoints.db` | Persistent local graph checkpoint file |
| `OPENAI_API_KEY` | empty | Required only in live mode; planning/analysis API |
| `OPENAI_MODEL` | `gpt-4o-mini` | A model supporting structured output; configure an available model in your account |
| `TAVILY_API_KEY` | empty | Required only in live mode; legitimate search API |
| `API_KEY` | empty | Optional on localhost; shared backend/UI access key, not per-user login |
| `API_BASE_URL` | `http://localhost:8000` | Streamlit-server → FastAPI URL; not a browser-side endpoint |
| `MAX_ITERATIONS` | `3` | 1–5 research cycles |
| `MAX_SOURCES` | `8` | 1–20 retained unique sources |
| `MAX_QUERIES` | `3` | 1–5 queries per cycle |
| `REQUESTS_PER_MINUTE` | `30` | Per-IP/process API requests; progress polling uses about 24/minute |
| `TEST_DATABASE_URL` | unset | **Tests only**: disposable database; fixtures drop/create tables! |

Live mode fails clearly on missing keys; it never silently substitutes offline
content. Credentials must be obtained in your own provider accounts and placed
only in `.env` or environment variables. Providers may charge per request. Source
access can fail even with valid keys. Research questions, prior report excerpts,
and selected source text are sent to OpenAI; queries are sent to Tavily.

A live runtime requires outbound access to the provider APIs and publisher
websites. The initial development sandbox allowed only GitHub/package registries;
therefore real OpenAI/Tavily requests were not exercised there. Automated tests
use provider mocks and real bundled documents.

Backend restart is needed after environment changes; restart Streamlit too. OS
environment variables override `.env`. Do not enable public host binding with an
empty key. For local rate-limit errors, wait 60 seconds or raise the limit in
`.env`, e.g. `REQUESTS_PER_MINUTE=120` for extensive manual UI/API testing.
