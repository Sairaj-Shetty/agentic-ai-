from pathlib import Path
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest


def test_seven_streamlit_pages_render():
    task = {
        "id": "demo-task",
        "status": "completed",
        "question": "Compare SSRF security defenses",
        "mode": "corpus",
        "error": None,
        "iteration": 1,
        "sources_collected": 0,
    }

    def request(method, url, **kwargs):
        if "/research?" in url:
            data = {"items": [task], "total": 1}
        elif url.endswith("/results"):
            data = {
                "report": "# Research report\nNo supported evidence in this UI fixture.",
                "metrics": {"outcome": "insufficient_evidence"},
            }
        elif url.endswith(("/sources", "/traces")):
            data = []
        elif url.endswith("/settings"):
            data = {"mode": "corpus"}
        else:
            data = task
        return httpx.Response(200, json=data, request=httpx.Request(method, url))

    with patch("httpx.request", side_effect=request):
        ui = AppTest.from_file(str(Path("ui/streamlit_app.py").resolve()), default_timeout=15).run()
        assert not ui.exception
        for page in [
            "New Research",
            "Live Execution Progress",
            "Research Reports",
            "Source Explorer",
            "Research History",
            "Settings",
            "Research Workspace",
        ]:
            ui.radio[0].set_value(page).run()
            assert not ui.exception, page
