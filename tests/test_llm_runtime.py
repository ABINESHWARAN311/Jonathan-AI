from pathlib import Path

import pytest

from jonathan.models.llm_runtime import LocalLLM, ModelUnavailableError, default_model_path


def test_missing_model_reports_configurable_path(tmp_path):
    runtime = LocalLLM(tmp_path / "missing.gguf")
    with pytest.raises(ModelUnavailableError, match="JONATHAN_MODEL_PATH"):
        runtime._load()


def test_default_model_path_uses_environment(monkeypatch, tmp_path):
    model = tmp_path / "custom.gguf"
    monkeypatch.setenv("JONATHAN_MODEL_PATH", str(model))
    assert default_model_path() == model
