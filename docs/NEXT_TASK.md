# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.4: Live Benchmark on V0.4.3 Default = V0.4 Occlusion Model + V0.4.3 Controller)
1. **Current State:** **V0.4.3** is implemented, verified, and committed on `feature/jump-rope-optimization` (`318 passed`, 112-round `tools/replay_ab.py` `early_floor=0, early_arc=0, wipes: 86->28, floor_tp: 2665->38, min_match=90.5%`, `diag_31..32 match=99.5%–100.0%`, `--check-jump-model-only --backend gpu` `passed: true`). Builds on V0.4.2's Phase C.3 breakthroughs (**Kanade PB `906` / `707.7s` ~860-jump streak**, **Roboco PB `804` / mean `516.3` / `100% >= 358`**, `whip 6/6`, `teleport_hold 21/21`) while fixing `hold55`'s short-jump height deficit (`100 ms` true high jump for `0.82 <= f < 1.15`), `f=0.43 Hz` over-boost (`150 ms` cap), and all 3 targeted `arc` drops (`270258 F3`, `368284 F1`, `887310 F2`).
2. **Run Phase C.4 Live Test (Kanade 6 rounds + Roboco 4 rounds, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Since no ONNX/TRT model files changed in V0.4.3, TensorRT loads the cached V0.4 FP16 engine immediately without a 5-minute rebuild.)*
3. **V0.4.3 Acceptance Target:**
   - First official **`999`**-cap hits (`270258` was `906` with `F2`/`F3` both now resolved!) and high `>=750–999` consistency across Kanade & Roboco.
4. **V1.0 Finalization & UI Redesign:**
   - Once `>= 90%` 999-cap hit rate is verified across 20 live rounds (confirming `100 ms` apex height via live telemetry), execute the UI redesign & launcher polish per user request.
