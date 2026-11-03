from pathlib import Path

import pytest

from trove_engine.config import get_settings, load_dotenv


def test_llm_disabled_without_key_or_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("TROVE_MAX_COST_USD", raising=False)
    settings = get_settings()
    assert not settings.anthropic_configured
    assert settings.max_cost_usd == 0
    assert not settings.llm_enabled


def test_key_without_cap_keeps_llm_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-real")
    monkeypatch.delenv("TROVE_MAX_COST_USD", raising=False)
    assert not get_settings().llm_enabled
    monkeypatch.setenv("TROVE_MAX_COST_USD", "2.5")
    settings = get_settings()
    assert settings.llm_enabled
    assert settings.max_cost_usd == 2.5


def test_negative_or_bad_cap_is_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TROVE_MAX_COST_USD", "-3")
    assert get_settings().max_cost_usd == 0
    monkeypatch.setenv("TROVE_MAX_COST_USD", "lots")
    assert get_settings().max_cost_usd == 0


def test_model_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TROVE_MODEL_BULK", "my-model")
    assert get_settings().models["bulk"] == "my-model"


def test_load_dotenv_parses_and_respects_existing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = tmp_path / ".env"
    env.write_text(
        "# comment\nexport TROVE_A=1\nTROVE_B='two words'\nTROVE_C=\"x\"\nTROVE_D=v # trailing\nBAD LINE\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TROVE_C", "kept")
    for key in ("TROVE_A", "TROVE_B", "TROVE_D"):
        monkeypatch.delenv(key, raising=False)
    loaded = load_dotenv(env)
    import os

    assert os.environ["TROVE_A"] == "1"
    assert os.environ["TROVE_B"] == "two words"
    assert os.environ["TROVE_C"] == "kept"
    assert os.environ["TROVE_D"] == "v"
    assert "TROVE_C" not in loaded
