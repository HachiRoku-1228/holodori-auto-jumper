# GEMINI.md — Hololive Dreams Hoppin' Rope Optimization Workspace

## 1. Workspace Layout & Rules
- `Holodori-auto-reference/` — **READ-ONLY** upstream `Holodori-Auto` v1.3.1 reference (`accelerators/tensorrt/`). NEVER modify.
- `<videos-dir>/` — Local recordings (`.mp4`) and diagnostic folders (`diag_*`, configured via `HOLODORI_VIDEOS_DIR`). Always use Unicode-safe file reads (`pathlib.Path`, `np.fromfile` + `cv2.imdecode`).
- `hoppin-rope-opt/` — Active development repo on branch `feature/jump-rope-optimization` (AGPL-3.0-only preserved).
- `.tools/` — Portable toolchain (`uv`, `mingit`, Python 3.13.7). Zero global PATH/registry changes.
- **Scope Guard:** Only optimize `components/jump_rope/` and offline analysis/replay `tools/`. Never modify sibling components (`cooking`, `fishing`, `high_low`, `puka_puka`).
- **Safety Red Line:** NEVER send real keyboard/mouse inputs to any live game window during automated execution. Live gameplay testing requires explicit user execution (Phase B).
- **Dependency Guard:** Never install `onnxruntime` or `onnxruntime-gpu` into `.venv`; keep `onnxruntime-directml==1.24.4` alongside `accelerators/tensorrt/`.

## 2. Standard Commands (PowerShell)
- **Run jump_rope unit tests (non-GUI):**
  ```powershell
  $env:PYTHONPATH = (Get-Location).Path
  Set-Location 'components/jump_rope'
  & '..\..\.venv\Scripts\python.exe' -m pytest -q
  ```
- **Model check (no window/capture/input):**
  ```powershell
  $env:PYTHONPATH = (Get-Location).Path
  $env:JUMPROPE_ENGINE_CACHE = 'analysis_out/engine_cache'
  Set-Location 'components/jump_rope'
  & '..\..\.venv\Scripts\python.exe' main_ui.py --check-only --report '..\..\analysis_out\trt-check.json'
  ```
- **Offline A/B Replay:**
  ```powershell
  & '.\.venv\Scripts\python.exe' 'tools/replay_ab.py' --videos-dir '<videos-dir>' --policies baseline v01 v02
  ```
- **Launch UI for live test (TensorRT FP16 + default policy):**
  ```powershell
  $env:PYTHONPATH = (Get-Location).Path
  Set-Location 'components/jump_rope'
  & '..\..\.venv\Scripts\python.exe' main_ui.py
  ```
  (Set `$env:JUMPROPE_POLICY = 'v02'` for V0.2 experimental test; `$env:JUMPROPE_BACKEND = 'directml'` to force DirectML.)

## 3. Current Milestone Status
- **Completed Offline:** V0.0 (DXGI probe + `mss` fallback), Ring Buffer Diagnostics, Offline Replay A/B Harness, V0.1 (`OptimizedJumpPolicy` default), V0.2 Experimental (`V02KalmanPolicy` + variable `hold_ms`).
- **Next:** Read `docs/NEXT_TASK.md` -> Phase B Live Testing (Kanade primary + Roboco control).
