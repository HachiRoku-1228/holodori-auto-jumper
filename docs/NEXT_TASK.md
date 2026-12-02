# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C: Live Benchmark on V0.4 Default = V0.4 Occlusion Model + V0.3.2 Controller)
1. **Current State:** **V0.4** is promoted, contract-verified, and committed on `feature/jump-rope-optimization` (`311 passed`, both `tensorrt-fp16` & `onnx-directml` verified). Held-out `diag_25..26` evaluation cut occlusion `miss_or_shrunk` by **`66.7%`** (`12 -> 4`), lifted `990`-frame rope detections `849 -> 956`, cut `diag_26` Roboco failure-window misses by **`81.3%`** (`32 -> 6`), preserved `99.62%` clean recall (`IoU=0.9487`), and kept TRT FP16 at **`4.012 ms` P50**.
2. **Run Phase C Live Test (Kanade 6 rounds + Roboco 4 rounds, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Note: First run after V0.4 upgrade will spend ~4.5–5 minutes (`~278 s` measured) building and caching the new TensorRT 10.13 FP16 engine before starting round 1; full `800–999` traces will now record without truncation thanks to V0.3.2's `24 MB` limit.)*
3. **V0.4 Acceptance Target:**
   - Verify whether Roboco's `HALF_B` occlusion misses resolve cleanly (`>= 500–750+`) and Kanade pushes average `>= 750–900` with **`999`**-cap breakthroughs.
4. **V1.0 Finalization & UI Redesign:**
   - Inspect untruncated `800–999` live traces; run 20-round soak verification (`>= 90%` 999-cap hit rate, optionally with `ring_diagnostics.py`), then perform UI redesign & launcher polish per user request.
