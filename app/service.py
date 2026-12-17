import logging
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from sqlalchemy import delete, select

from app.db import Event, Finding, Report, ResearchSession, StoredSource, Subtask, Task
from app.schemas import utcnow
from app.workflow import Workflow

log = logging.getLogger(__name__)


class ResearchService:
    """Single-process durable local worker. Database is authoritative; no fake progress."""

    def __init__(self, config, sessions):
        self.config, self.sessions = config, sessions
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="research")
        self.lock = threading.Lock()
        self.pending = set()
        Path(config.checkpoint_path).parent.mkdir(parents=True, exist_ok=True)

    def create(self, question, parent=None):
        with self.lock, self.sessions.begin() as db:
            if len(self.pending) >= 20:
                raise OverflowError("Research queue is full")
            session_id = parent.session_id if parent else str(uuid.uuid4())
            if parent is None:
                db.add(ResearchSession(id=session_id))
                db.flush()
            task = Task(
                question=question,
                parent_id=parent.id if parent else None,
                session_id=session_id,
                mode=self.config.research_mode,
            )
            db.add(task)
            db.flush()
            task_id = task.id
            self.pending.add(task_id)
        self.executor.submit(self.run, task_id)
        return task_id

    def submit(self, task_id):
        with self.lock:
            if task_id in self.pending:
                return
            self.pending.add(task_id)
        with self.sessions.begin() as db:
            db.get(Task, task_id).status = "queued"
        self.executor.submit(self.run, task_id)

    def recover(self):
        with self.sessions() as db:
            ids = list(db.scalars(select(Task.id).where(Task.status.in_(["queued", "running"]))))
        for task_id in ids:
            self.submit(task_id)

    def persist(self, task_id, state):
        with self.sessions.begin() as db:
            task = db.get(Task, task_id)
            task.state, task.updated_at = state, utcnow()
            for table in (Subtask, StoredSource, Finding, Event):
                db.execute(delete(table).where(table.task_id == task_id))
            for i, text in enumerate(state.get("plan", {}).get("subtasks", [])):
                db.add(Subtask(id=f"{task_id}:{i}", task_id=task_id, description=text))
            for source in state.get("sources", []):
                db.add(
                    StoredSource(
                        id=f"{task_id}:{source['id']}",
                        task_id=task_id,
                        url=source["url"],
                        data=source,
                    )
                )
            for i, claim in enumerate(state.get("verified", [])):
                db.add(Finding(id=f"{task_id}:{i}", task_id=task_id, data=claim))
            for i, event in enumerate(state.get("trace", [])):
                db.add(Event(id=f"{task_id}:{i}", task_id=task_id, data=event))
            if state.get("report"):
                report = db.get(Report, task_id)
                if report is None:
                    db.add(
                        Report(task_id=task_id, markdown=state["report"], metrics=state["metrics"])
                    )
                else:
                    report.markdown, report.metrics = state["report"], state["metrics"]

    def run(self, task_id):
        try:
            with self.sessions.begin() as db:
                task = db.get(Task, task_id)
                if task.mode != self.config.research_mode:
                    raise ValueError(
                        "Task mode differs from server mode; restore original mode to resume"
                    )
                context = ""
                if task.parent_id:
                    parent = db.get(Task, task.parent_id)
                    context = parent.state.get("report", "")[:6000]
                initial = {
                    "task_id": task_id,
                    "question": task.question,
                    "context": context,
                    "started_at": time.time(),
                }
                task.status, task.error = "running", None
            with sqlite3.connect(self.config.checkpoint_path, check_same_thread=False) as conn:
                saver = SqliteSaver(conn)
                graph = Workflow(
                    self.config, saver=saver, persist=lambda s: self.persist(task_id, s)
                ).graph
                run_config = {"configurable": {"thread_id": task_id}, "recursion_limit": 50}
                checkpoint = graph.get_state(run_config)
                if checkpoint.values and not checkpoint.next:
                    result = checkpoint.values
                else:
                    result = graph.invoke(None if checkpoint.values else initial, run_config)
                self.persist(task_id, result)
            with self.sessions.begin() as db:
                task = db.get(Task, task_id)
                task.status, task.updated_at = "completed", utcnow()
        except Exception as exc:
            log.error("Research failed task=%s error_type=%s", task_id, type(exc).__name__)
            with self.sessions.begin() as db:
                task = db.get(Task, task_id)
                task.status = "failed"
                task.error = f"Execution failed ({type(exc).__name__}); inspect configuration or resume after fixing the cause."
        finally:
            with self.lock:
                self.pending.discard(task_id)

    def close(self):
        self.executor.shutdown(wait=True)
