# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.3: Live Benchmark on V0.4.2 Default = V0.4 Occlusion Model + V0.4.2 Controller)
1. **Current State:** **V0.4.2** is implemented, verified, and committed on `feature/jump-rope-optimization` (`316 passed`, 102-round `tools/replay_ab.py` `early_floor=0, early_arc=0, wipes: 79->23, floor_tp: 2241->34, min_match=90.5%`, `diag_29..30 match=98.9%–100.0%`, `--check-jump-model-only --backend gpu` `passed: true`). Builds on V0.4.1's Phase C.2 breakthrough (**combined mean `530.1`**, Kanade **`523.0` (`659,606,565,356,565,387`)**, Roboco **`540.75` (`641,506,581,435`)**, `100% >= 356`, `70% >= 500`, `teleport_hold 31/31`, `hold55 28/30`) while targeting **`22–24/30 (73–80%)`** of V0.4.1's remaining losses.
2. **Run Phase C.3 Live Test (Kanade 6 rounds + Roboco 4 rounds, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Since no ONNX/TRT model files changed in V0.4.2, TensorRT loads the cached V0.4 FP16 engine immediately without a 5-minute rebuild.)*
3. **V0.4.2 Acceptance Target:**
   - Eliminate Slow-Mode `HALF_B` takeoff collisions, edge-band fast brakes, and rapid `arc` deep-drop misses, pushing average **`>= 750–900`** with **`999`**-cap breakthroughs.
4. **If Remaining `rf=0, bw=1` Fast Brakes or Rare Edge Cases Persist -> V0.4.3 / V1.0:**
   - Tune surgically if needed against the updated corpus; once `>= 90%` 999-cap hit rate is verified across 20 live rounds, execute the UI redesign & launcher polish.
