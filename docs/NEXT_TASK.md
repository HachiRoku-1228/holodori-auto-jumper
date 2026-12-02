# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.2: Live Benchmark on V0.4.1 Default = V0.4 Occlusion Model + V0.4.1 Controller)
1. **Current State:** **V0.4.1** is implemented, verified, and committed on `feature/jump-rope-optimization` (`314 passed`, 92-round `tools/replay_ab.py` `early_floor=0, early_arc=0, wipes: 73->19, min_match=92.4%`, `diag_25..28 match=99.1%–100.0%`, `--check-jump-model-only --backend gpu` `passed: true`). Builds directly on V0.4's Phase C gains (Roboco **PB `672` / Mean PB `464.5`**, live `rope_det = 99.08%–99.61%`, zero trace truncation) while fixing **`13/30 (43.3%)`** of V0.4 failures (`9–10` fast-`floor` `red_fire` brakes, `3` multi-frame overhead `arc` mirror teleports, `1` deep-drop `arc` gap).
2. **Run Phase C.2 Live Test (Kanade 6 rounds + Roboco 4 rounds, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Since no ONNX/TRT model files changed in V0.4.1, TensorRT loads the cached V0.4 FP16 engine immediately without a 5-minute rebuild.)*
3. **V0.4.1 Acceptance Target:**
   - Eliminate fast-`floor` `red_fire` early lands and multi-frame overhead mirror teleports on Kanade/Roboco, pushing mean `>= 600–750+` with **`999`**-cap breakthroughs.
4. **If `blue_wind` Turbo Brake / Smoke Phantom Persist -> V0.4.2 / V1.0:**
   - If Phase C.2 shows `blue_wind`-gated `arc` deceleration or `502715 F2` upper-smoke phantom remains significant, tune surgically against the updated corpus; once `>= 90%` 999-cap hit rate is verified across 20 live rounds, execute the UI redesign & launcher polish.
