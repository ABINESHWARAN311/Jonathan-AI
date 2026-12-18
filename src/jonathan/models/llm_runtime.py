"""Lazy local GGUF inference through llama-cpp-python."""

from __future__ import annotations

import ctypes
import os
import sys
import sysconfig
from pathlib import Path
from typing import Any


class ModelUnavailableError(RuntimeError):
    """Raised when the configured local model cannot be loaded."""


# Keep Windows DLL directory registrations and loaded dependency handles alive.
_DLL_DIRECTORY_HANDLES: list[Any] = []
_PRELOADED_DLL_HANDLES: list[Any] = []
_WINDOWS_DLLS_PREPARED = False


def _prepare_windows_dll_search() -> None:
    """Register and preload llama.cpp's Windows DLL dependencies."""
    global _WINDOWS_DLLS_PREPARED
    if sys.platform != "win32" or _WINDOWS_DLLS_PREPARED:
        return

    purelib = Path(sysconfig.get_paths()["purelib"])
    llama_root = purelib / "llama_cpp"
    nvidia_root = purelib / "nvidia"

    # Official wheels commonly use "lib"; some Windows CUDA builds also
    # ship a "bin" directory. Register both and keep the handles alive.
    directories: list[Path] = []
    for folder_name in ("bin", "lib"):
        folder = llama_root / folder_name
        if folder.is_dir():
            directories.append(folder)

    if nvidia_root.is_dir():
        directories.extend(
            child / "bin"
            for child in nvidia_root.iterdir()
            if child.is_dir() and (child / "bin").is_dir()
        )

    for directory in directories:
        try:
            _DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(directory)))
        except OSError:
            continue

    external_names = (
        "cudart64_12.dll",
        "cublas64_12.dll",
        "cublasLt64_12.dll",
        "nvrtc64_120_0.dll",
        "nvrtc64_120_0.alt.dll",
    )
    internal_names = (
        "ggml-base.dll",
        "ggml-cpu.dll",
        "ggml.dll",
        "ggml-cuda.dll",
    )

    def find_dll(name: str, roots: list[Path]) -> Path | None:
        for root in roots:
            candidate = root / name
            if candidate.is_file():
                return candidate
        return None

    for name in external_names:
        path = find_dll(name, directories)
        if path is not None:
            _PRELOADED_DLL_HANDLES.append(ctypes.WinDLL(str(path)))

    for name in internal_names:
        path = find_dll(name, directories)
        if path is not None:
            _PRELOADED_DLL_HANDLES.append(ctypes.WinDLL(str(path)))

    _WINDOWS_DLLS_PREPARED = True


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

        _prepare_windows_dll_search()
        try:
            from llama_cpp import Llama
        except (ImportError, OSError, RuntimeError) as exc:
            raise ModelUnavailableError(
                "Could not load llama-cpp-python. On Windows, verify that its "
                "CUDA wheel and NVIDIA runtime DLLs are installed. "
                f"Underlying error: {exc}"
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
    return (
        model_dir
        / "reasoning"
        / "qwen3-4b-instruct"
        / "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
    )
