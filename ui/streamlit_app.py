"""Streamlit is server-side: API keys never enter browser JavaScript."""

import os

import httpx
import streamlit as st

st.set_page_config(page_title="Research Assistant", page_icon="📚", layout="wide")
BASE = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
# Also read .env without showing secrets in Settings.
from dotenv import load_dotenv

load_dotenv()
BASE = os.getenv("API_BASE_URL", BASE).rstrip("/")


def api(path, method="GET", body=None, raw=False):
    try:
        response = httpx.request(
            method,
            BASE + path,
            json=body,
            headers={"X-API-Key": os.getenv("API_KEY", "")},
            timeout=30,
        )
        response.raise_for_status()
        return response.content if raw else response.json()
    except (httpx.HTTPError, ValueError):
        st.error(
            "API request failed. Check backend availability, API key, rate limit, and task status."
        )
        return None


st.title("Research Assistant")
st.caption("Bounded autonomous research · Evidence-linked findings · Transparent execution")
page = st.sidebar.radio(
    "Navigate",
    [
        "Research Workspace",
        "New Research",
        "Live Execution Progress",
        "Research Reports",
        "Source Explorer",
        "Research History",
        "Settings",
    ],
)
history = api("/research?limit=100")
items = history["items"] if history else []
lookup = {t["id"]: t for t in items}
if items:
    chosen = st.sidebar.selectbox(
        "Research task",
        list(lookup),
        index=list(lookup).index(st.session_state.task_id)
        if st.session_state.get("task_id") in lookup
        else 0,
        format_func=lambda k: f"{lookup[k]['status']} · {lookup[k]['question'][:55]}",
    )
    st.session_state.task_id = chosen
else:
    chosen = None
st.sidebar.caption("Single-user local application. Do not expose without authentication and TLS.")

if page == "New Research":
    st.subheader("Start a research task")
    st.info(
        "Corpus mode covers OWASP SSRF and prompt-injection guidance only. Live mode requires API keys and Internet access."
    )
    with st.form("new"):
        question = st.text_area(
            "Research question",
            "Compare SSRF and prompt injection defenses for an AI research assistant.",
            max_chars=2000,
        )
        if st.form_submit_button("Start research"):
            result = api("/research", "POST", {"question": question})
            if result:
                st.session_state.task_id = result["task_id"]
                st.success("Task queued. Open Live Execution Progress.")
elif page == "Settings":
    st.subheader("Runtime settings")
    cfg = api("/settings")
    if cfg:
        st.json(cfg)
    st.write(
        "Configure secrets in the backend .env file, never in source control. Restart both processes after changing mode or credentials."
    )
elif page == "Research History":
    st.subheader("Research history")
    st.dataframe(items, use_container_width=True)
    st.caption("Latest 100 tasks. Full paginated history is available through GET /research.")
elif chosen:
    task = lookup[chosen]
    st.subheader(task["question"])
    if page == "Live Execution Progress":

        @st.fragment(run_every="5s")
        def progress():
            current = api(f"/research/{chosen}")
            if current:
                cols = st.columns(3)
                cols[0].metric("Status", current["status"])
                cols[1].metric("Iterations", current["iteration"])
                cols[2].metric("Sources collected", current["sources_collected"])
                if current["error"]:
                    st.error(current["error"])
                st.dataframe(api(f"/research/{chosen}/traces") or [], use_container_width=True)
                st.caption(
                    "Refreshes from persisted backend state every five seconds; no simulated progress."
                )

        progress()
    elif page == "Source Explorer":
        for source in api(f"/research/{chosen}/sources") or []:
            with st.expander(source["title"]):
                st.write({k: v for k, v in source.items() if k != "content"})
                st.text(source["content"])
    elif page == "Research Reports":
        if task["status"] == "completed":
            result = api(f"/research/{chosen}/results")
            if result:
                st.markdown(result["report"], unsafe_allow_html=False)
                st.json(result["metrics"])
                for fmt, ext in [("markdown", "md"), ("pdf", "pdf")]:
                    if st.button(f"Prepare {fmt} export"):
                        data = api(f"/research/{chosen}/export?format={fmt}", raw=True)
                        if data:
                            st.download_button(f"Download {ext}", data, f"research.{ext}")
        else:
            st.info("Report is available after the task completes.")
    else:
        st.write({k: v for k, v in task.items() if k != "question"})
        if task["status"] == "failed" and st.button("Resume from checkpoint"):
            if api(f"/research/{chosen}/resume", "POST"):
                st.success("Resume requested")
        if task["status"] == "completed":
            with st.form("followup"):
                question = st.text_area("Follow-up research question", max_chars=2000)
                if st.form_submit_button("Continue research"):
                    result = api(f"/research/{chosen}/continue", "POST", {"question": question})
                    if result:
                        st.session_state.task_id = result["task_id"]
                        st.success("Follow-up queued with prior report context.")
            others = [k for k in lookup if k != chosen and lookup[k]["status"] == "completed"]
            if others:
                other = st.selectbox(
                    "Compare with", others, format_func=lambda k: lookup[k]["question"][:80]
                )
                if st.button("Compare evidence"):
                    st.json(api(f"/compare?left={chosen}&right={other}"))
else:
    st.info("Choose New Research to create your first task.")
