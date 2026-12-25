"""Tests for AI structured JSON validation, type normalization, 1-retry recovery, and provider errors."""

import json
import pytest

from app.models.analysis import MethodologyProfileData, SynthesisOutput
from app.services.ai_provider import (
    AIConfigurationError,
    AIProviderClient,
    AIValidationError,
)


def test_pydantic_normalizes_inconsistent_ai_types():
    """Verify model validators coerce lists/strings/nulls without crashing."""
    raw = {
        "paper_title": ["Graph", "Method"],
        "overview": {
            "research_problem": None,
            "research_objective": ["Improve accuracy", "Reduce latency"],
            "main_contribution": "",
            "research_domain": "Software Engineering",
        },
        "methodology": {
            "algorithms_or_techniques": "Random Forest\nXGBoost",
            "preprocessing_techniques": None,
            "dataset_size": 12400,
        },
        "evidence": [
            {
                "claim": "Uses SMOTE",
                "page_number": "Page 3",
                "passage": "Preprocessing includes SMOTE oversampling.",
            }
        ],
    }
    parsed = SynthesisOutput.model_validate(raw)
    assert "Graph" in parsed.paper_title
    assert parsed.overview.research_problem == "Not specified in the paper"
    assert "Improve accuracy" in parsed.overview.research_objective
    assert parsed.methodology.algorithms_or_techniques == ["Random Forest", "XGBoost"]
    assert parsed.methodology.dataset_size == "12400"
    assert parsed.evidence[0].page_number == 3


@pytest.mark.asyncio
async def test_ai_validation_retries_once_and_recovers(temp_env, monkeypatch: pytest.MonkeyPatch):
    client = AIProviderClient()
    calls = 0

    async def fake_call(system_prompt: str, user_prompt: str) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "NOT VALID JSON AT ALL"
        return json.dumps({"research_design": "Empirical study", "dataset_name": "PROMISE"})

    monkeypatch.setattr(client, "_call_provider", fake_call)
    res = await client.generate_structured("sys", "usr", MethodologyProfileData)
    assert calls == 2
    assert res.research_design == "Empirical study"
    assert res.dataset_name == "PROMISE"


@pytest.mark.asyncio
async def test_ai_validation_fails_after_one_retry(temp_env, monkeypatch: pytest.MonkeyPatch):
    client = AIProviderClient()
    calls = 0

    async def always_bad(system_prompt: str, user_prompt: str) -> str:
        nonlocal calls
        calls += 1
        return "Still broken output"

    monkeypatch.setattr(client, "_call_provider", always_bad)
    with pytest.raises(AIValidationError):
        await client.generate_structured("sys", "usr", MethodologyProfileData)
    assert calls == 2


@pytest.mark.asyncio
async def test_missing_api_key_raises_configuration_error(temp_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    from app.config import get_settings

    get_settings.cache_clear()
    client = AIProviderClient()
    with pytest.raises(AIConfigurationError):
        await client._call_provider("sys", "usr")
