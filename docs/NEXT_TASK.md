# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.7/C.8: Live GPU Contention & Benchmark Audit on V0.5.1)
1. **Current State:** **V0.5.1** is implemented, verified, and committed on `feature/jump-rope-optimization` (building on V0.5 `caebbc7`):
   - **TensorRT CUDA Graph (`cuda_driver.py`, `model_runtime.py`, `detector.py`):** Packages `HtoD -> rgb_to_chw -> execute_async_v3 -> DtoH` into a single `cuGraphLaunch` (`JUMPROPE_CUDA_GRAPH=1`, automatic eager fallback). Real RTX 4050 `384×640` A/B (`200` iters): `inf P50 3.508 -> 1.378 ms (-60.7%)`, `P95 5.800 -> 2.221 ms (-61.7%)`, `total P50 4.463 -> 2.398 ms (-46.3%)`, `max_diff = 0.0`.
   - **Auto E2E Latency Compensation (`timing_control.py`, `jump_rope_bot.py`):** `AutoLatencyCompensator` (`JUMPROPE_AUTO_LATENCY=1`) compensates `control_ms`, `0.5 * frame_dt_ms`, and capture staleness (`dxgi=0`, `mss/screen=+6.0 ms`) without double-counting `model_ms` (`±1.5 ms` deadband on RTX 4050 baseline, clamped `[-8, +20] ms`, logs `auto_latency_offset_ms`).
   - **Tests & Smoke Checks:** `pytest -q -m "not gui"` (**`336 passed, 2 skipped, 32 deselected in 18.65s`**), `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`), `--backend directml` (`passed: true, onnx-directml, torch_imported: false`).
   - *(Initial 2 `diag_39` V0.5 rounds before V0.5.1 hit `999 endH=2` + `286`, `v05_bw_hold = 21/21 [100%]`, showing live WDDM contention kept eager `inf P50 = 6.27–6.48 ms`.)*
2. **Run Live Verification on V0.5.1 (`tensorrt-fp16`, timing `0`, Developer Mode ON; optional comparison with 1 `directml` round if desired):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Zero TensorRT rebuild needed — reuses your existing cached `384×640` engine immediately!)*
3. **Verify V0.5.1 Live Targets:**
   - Check Task Manager `3D` GPU usage, live `inf_ms` (`< 6.2 ms`), host capture FPS / `>50 ms` stalls, and `auto_latency_offset_ms` (~`0 ms` on RTX 4050 + `dxgi`).
4. **Post-V0.5.1 Roadmap (User-Prioritized):**
   1. **UI Polish & Program Interface Optimization:** Environment preflight checks (16:9 ratio, primary monitor, admin/UAC check, HDR warning), backend selector (Auto / TensorRT / DirectML), and clear first-run TensorRT build progress messaging.
   2. **Optional Multiplayer Mode Adaptation:** Evaluate single-heart death + respawn-wait behavior (separate branch/build for testing if needed).
   3. **Open-Source GitHub Release Prep:** Clean local paths, AGPL-3.0 + upstream `Holodori-Auto` / `HoppinRope` attribution (`LICENSES.md`, `components/jump_rope/NOTICE.md`, `SOURCE-ORIGINS.json`), and cross-GPU documentation.
