"""Lazy local GGUF inference through llama-cpp-python."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


class ModelUnavailableError(RuntimeError):
    """Raised when the configured local model cannot be loaded."""


class LocalLLM:
    """Loads one local GGUF model on first use and keeps it resident."""

    def __init__(self, model_path: Path, *, n_ctx: int = 4096, n_gpu_layers: int = 35) -> None:
        self.model_path = Path(model_path)
        self.n_ctx = n_ctx
        self.n_gpu_layers = n_gpu_layers
        self._model: Any | None = None

    def _load(self) -> Any:
        if self._model is not None:
            return self._model
        if not self.model_path.is_file():
            raise ModelUnavailableError(
                f"Local model not found: {self.model_path}. Set JONATHAN_MODEL_PATH "
                "to the downloaded .gguf file."
            )
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise ModelUnavailableError(
                "The local inference runtime is not installed. Install it with "
                "'python -m pip install -e ".[local-llm]"'."
            ) from exc

        try:
            self._model = Llama(
                model_path=str(self.model_path),
                n_ctx=self.n_ctx,
                n_gpu_layers=self.n_gpu_layers,
                verbose=False,
            )
        except Exception as exc:
            raise ModelUnavailableError(
                f"Could not load the local GGUF model: {exc}"
            ) from exc
        return self._model

    def complete_json(self, *, system_prompt: str, user_prompt: str) -> str:
        model = self._load()
        try:
            response = model.create_chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=384,
            )
            return str(response["choices"][0]["message"]["content"])
        except Exception as exc:
            raise ModelUnavailableError(f"Local model inference failed: {exc}") from exc


def default_model_path() -> Path:
    override = os.environ.get("JONATHAN_MODEL_PATH")
    if override:
        return Path(override).expanduser()
    model_dir = Path(os.environ.get("JONATHAN_MODEL_DIR", "D:/Jonathan/models"))
    filename = "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
    return model_dir / filename
