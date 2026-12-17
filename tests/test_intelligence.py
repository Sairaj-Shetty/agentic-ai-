from unittest.mock import MagicMock, patch

from app.intelligence import LiveIntelligence
from app.schemas import Analysis, Plan


def test_live_intelligence_uses_separate_structured_calls(config):
    config.openai_api_key = "test-not-real"
    plan = Plan(
        objective="Research security",
        subtasks=["Collect sources"],
        queries=["SSRF official guidance"],
    )
    analysis = Analysis(gaps=["Need additional independent sources"])
    with patch("app.intelligence.ChatOpenAI") as model:
        model.return_value.with_structured_output.side_effect = [
            MagicMock(invoke=MagicMock(return_value=plan)),
            MagicMock(invoke=MagicMock(return_value=analysis)),
        ]
        agent = LiveIntelligence(config)
        assert agent.plan("Research security defenses", "prior context") == plan
        assert agent.analyze("Research security defenses", [], []) == analysis
        assert model.return_value.with_structured_output.call_count == 2
        assert model.call_args.kwargs["max_retries"] == 0
