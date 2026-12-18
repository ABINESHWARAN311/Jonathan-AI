# Windows local LLM setup (Python 3.12, NVIDIA GPU)

This project uses `llama-cpp-python` for local GGUF inference. On Windows, installing
`llama-cpp-python` from source may require Visual Studio C++ Build Tools and a full
CMake toolchain. Prefer a compatible prebuilt wheel.

## Tested wheel candidate

The project has been manually tested with this third-party Windows CUDA wheel:

- Release: [JamePeng llama-cpp-python v0.3.38 cu128 Basic](https://github.com/JamePeng/llama-cpp-python/releases/tag/v0.3.38-cu128-Basic-win-20260504)
- Asset: `llama_cpp_python-0.3.38+cu128.basic-cp312-cp312-win_amd64.whl`
- Python ABI: CPython 3.12, 64-bit Windows
- SHA-256: `7d55448f48c69a04b4358afb33f630a4c525224dde879e86e7fc6656bf3858fe`

This is a third-party build, not an official upstream binary. Review its release provenance
and checksum before installing it. Do not install a wheel built for a different Python ABI.

## Install into Jonathan's virtual environment

Download the wheel asset from the release page into your Downloads folder. Then, from
the Jonathan project directory, activate the project's own virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the NVIDIA runtime dependencies and the downloaded wheel:

```powershell
python -m pip install nvidia-cuda-runtime-cu12 nvidia-cublas-cu12 nvidia-cuda-nvrtc-cu12
python -m pip install --force-reinstall --no-deps "$env:USERPROFILE\Downloads\llama_cpp_python-0.3.38+cu128.basic-cp312-cp312-win_amd64.whl"
```

The `--no-deps` flag prevents pip from replacing the tested wheel with a source
distribution. The NVIDIA Python packages provide CUDA runtime, cuBLAS, and NVRTC DLLs.
The installed NVIDIA display driver must also support the CUDA runtime used by the wheel.

## Configure the model

The default reasoning model path is:

```text
D:\Jonathan\models\reasoning\qwen3-4b-instruct\Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf
```

Override it when needed:

```powershell
$env:JONATHAN_MODEL_PATH = "D:\path\to\your-model.gguf"
```

## Verify from Jonathan

With the project's virtual environment active:

```powershell
python -c "from jonathan.models.llm_runtime import LocalLLM, default_model_path; print(default_model_path()); print('Runtime module imported')"
python -m jonathan
```

Then issue a natural-language request that needs local intent interpretation. Jonathan
loads the model lazily on first use. Its Windows loader registers both `llama_cpp\bin`
and `llama_cpp\lib` layouts and preloads available NVIDIA dependencies before importing
`llama_cpp`.

## Notes

- Keep model inference local. Browser navigation may still access the internet when you
  explicitly ask Jonathan to use a website; this is separate from AI inference.
- A successful Python import is not proof of successful inference. Verify with an actual
  prompt and inspect the llama.cpp logs for GPU layer offloading.
- GPU layer count and context size affect VRAM use. Start conservatively on GPUs with 8 GB
  VRAM and increase only after checking memory use.
- If the wheel fails to load, capture the complete traceback and the output of
  `python -m pip show llama-cpp-python`. Do not delete the working test environment
  until the project environment has passed the same inference test.
