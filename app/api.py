import hmac
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func, select

from app.config import settings
from app.db import Task, make_db
from app.reporting import export_pdf
from app.schemas import ResearchRequest
from app.service import ResearchService


def create_app(config=None, sessions=None):
    config = config or settings()
    config.validate_mode()
    engine = None
    if sessions is None:
        engine, sessions = make_db(config.database_url)

    @asynccontextmanager
    async def lifespan(app):
        # Migrations are explicit (alembic upgrade head); avoid silently changing production schema.
        app.state.service = ResearchService(config, sessions)
        app.state.service.recover()
        yield
        app.state.service.close()
        if engine:
            engine.dispose()

    app = FastAPI(title="Agentic Research Assistant", version="0.1.0", lifespan=lifespan)
    counters, rate_lock = defaultdict(deque), threading.Lock()

    @app.middleware("http")
    async def access(request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        if config.api_key and not hmac.compare_digest(
            request.headers.get("X-API-Key", "").encode("utf-8"), config.api_key.encode("utf-8")
        ):
            return Response('{"detail":"Invalid API key"}', 401, media_type="application/json")
        # Do not trust X-Forwarded-For from callers. Shared proxy traffic shares the budget.
        identity = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with rate_lock:
            for key in list(counters):
                if not counters[key] or counters[key][-1] < now - 60:
                    del counters[key]
            if identity not in counters and len(counters) >= 10000:
                return Response(status_code=429, headers={"Retry-After": "60"})
            bucket = counters[identity]
            while bucket and bucket[0] < now - 60:
                bucket.popleft()
            if len(bucket) >= config.requests_per_minute:
                return Response(
                    '{"detail":"Rate limit exceeded"}',
                    429,
                    media_type="application/json",
                    headers={"Retry-After": "60"},
                )
            bucket.append(now)
        # Reject huge bodies before Pydantic parsing. Chunked bodies are checked as streamed bytes.
        if request.method in {"POST", "PUT", "PATCH"}:
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 16384:
                    return Response(status_code=413)
            request._body = bytes(body)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def db_session():
        with sessions() as db:
            yield db

    def get_task(task_id, db):
        from uuid import UUID

        try:
            UUID(task_id)
        except ValueError:
            raise HTTPException(422, "Invalid task ID")
        task = db.get(Task, task_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        return task

    def summary(task):
        state = task.state
        return {
            "id": task.id,
            "parent_id": task.parent_id,
            "session_id": task.session_id,
            "question": task.question,
            "mode": task.mode,
            "status": task.status,
            "created_at": task.created_at,
            "updated_at": task.updated_at,
            "iteration": state.get("iteration", 0),
            "sources_collected": len(state.get("sources", [])),
            "error": task.error,
            "current_step": state.get("trace", [{}])[-1].get("agent"),
        }

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": config.research_mode}

    @app.get("/settings")
    def public_settings():
        return {
            "mode": config.research_mode,
            "max_iterations": config.max_iterations,
            "max_sources": config.max_sources,
            "max_queries": config.max_queries,
            "auth_enabled": bool(config.api_key),
            "llm_configured": bool(config.openai_api_key),
            "search_configured": bool(config.tavily_api_key),
        }

    @app.post("/research", status_code=202)
    def start(body: ResearchRequest):
        try:
            return {"task_id": app.state.service.create(body.question), "status": "queued"}
        except OverflowError as exc:
            raise HTTPException(429, str(exc))

    @app.get("/research")
    def history(
        limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), db=Depends(db_session)
    ):
        tasks = db.scalars(
            select(Task).order_by(Task.created_at.desc()).limit(limit).offset(offset)
        )
        return {
            "items": [summary(t) for t in tasks],
            "total": db.scalar(select(func.count()).select_from(Task)),
        }

    @app.get("/research/{task_id}")
    def status(task_id: str, db=Depends(db_session)):
        return summary(get_task(task_id, db))

    @app.get("/research/{task_id}/results")
    def results(task_id: str, db=Depends(db_session)):
        task = get_task(task_id, db)
        if task.status != "completed":
            raise HTTPException(409, "Research not completed")
        return {
            **summary(task),
            "report": task.state.get("report"),
            "metrics": task.state.get("metrics"),
            "plan": task.state.get("plan"),
            "findings": task.state.get("verified", []),
            "gaps": task.state.get("gaps", []),
        }

    @app.get("/research/{task_id}/sources")
    def sources(task_id: str, db=Depends(db_session)):
        return get_task(task_id, db).state.get("sources", [])

    @app.get("/research/{task_id}/traces")
    def traces(task_id: str, db=Depends(db_session)):
        return get_task(task_id, db).state.get("trace", [])

    @app.post("/research/{task_id}/continue", status_code=202)
    def followup(task_id: str, body: ResearchRequest, db=Depends(db_session)):
        parent = get_task(task_id, db)
        if parent.status != "completed":
            raise HTTPException(409, "Complete the parent task first")
        try:
            return {
                "task_id": app.state.service.create(body.question, parent),
                "parent_id": task_id,
            }
        except OverflowError as exc:
            raise HTTPException(429, str(exc))

    @app.post("/research/{task_id}/resume", status_code=202)
    def resume(task_id: str, db=Depends(db_session)):
        task = get_task(task_id, db)
        if task.status != "failed":
            raise HTTPException(409, "Only failed tasks can be resumed")
        if task.mode != config.research_mode:
            raise HTTPException(409, "Restore the original research mode before resuming")
        app.state.service.submit(task_id)
        return {"task_id": task_id, "status": "queued"}

    @app.get("/research/{task_id}/export")
    def export(
        task_id: str,
        format: str = Query("markdown", pattern="^(markdown|pdf)$"),
        db=Depends(db_session),
    ):
        task = get_task(task_id, db)
        if task.status != "completed":
            raise HTTPException(409, "Research not completed")
        md = task.state["report"]
        if format == "pdf":
            return Response(
                export_pdf(md),
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="research-{task_id}.pdf"'},
            )
        return Response(
            md,
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="research-{task_id}.md"'},
        )

    @app.get("/compare")
    def compare(left: str, right: str, db=Depends(db_session)):
        a, b = get_task(left, db), get_task(right, db)
        if a.status != "completed" or b.status != "completed":
            raise HTTPException(409, "Both tasks must be completed")
        from app.tools import canonical_url

        sa = {canonical_url(s["url"]) for s in a.state.get("sources", [])}
        sb = {canonical_url(s["url"]) for s in b.state.get("sources", [])}
        return {
            "left": {
                "question": a.question,
                "findings": a.state.get("verified", []),
                "metrics": a.state.get("metrics"),
            },
            "right": {
                "question": b.question,
                "findings": b.state.get("verified", []),
                "metrics": b.state.get("metrics"),
            },
            "shared_sources": sorted(sa & sb),
            "left_only_sources": sorted(sa - sb),
            "right_only_sources": sorted(sb - sa),
            "limitations": "Structural evidence comparison, not automated semantic contradiction resolution.",
        }

    return app


app = create_app()
