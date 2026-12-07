# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.5: Live Benchmark on V0.4.4 Default = V0.4 Occlusion Model + V0.4.4 Controller)
1. **Current State:** **V0.4.4** is implemented, verified, and committed on `feature/jump-rope-optimization` (`320 passed`, 124-round `tools/replay_ab.py` `early_floor=0, early_arc=0, wipes: 93->31, floor_tp: 3164->45, min_match=87.6%`, `diag_33..34 match=98.9%–100.0%`, `--check-jump-model-only --backend gpu` `passed: true`). Builds on V0.4.3's Phase C.4 breakthroughs (**New All-Time PB `924`**, **Kanade Mean PB `581.83` / Median `567.0` / `100% >= 351`**, combined 12-round `mean=533.58`) while targeting `25/36 (69.4%)` of V0.4.3's remaining failures via unconditional `floor HALF_B` `100/115 ms` braking clearance, `165 ms` `HALF_B` `280*(1/f-1/0.74)` boost, `y_top<0.26` tier-2 teleport hold + `deep_drop>=0.30` unblock, and `kt<=345 ms` / `y_top>=0.36` `whip` rescue.
2. **Run Phase C.5 Live Test (Kanade 6 rounds + Roboco 4–6 rounds, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Since no ONNX/TRT model files changed in V0.4.4, TensorRT loads the cached V0.4 FP16 engine immediately without a 5-minute rebuild.)*
3. **V0.4.4 Acceptance Target:**
   - First official **`999`**-cap hits (`254627` was `924` with its ending `B1` whip failure now rescued!) and `>= 750–999` consistency across Kanade & Roboco.
4. **V1.0 Finalization & UI Redesign:**
   - Once `>= 90%` 999-cap hit rate is verified across 20 live rounds, execute the UI redesign & launcher polish per user request.
