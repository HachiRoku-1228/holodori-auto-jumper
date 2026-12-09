# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.6: Live `999`-Consistency Benchmark on V0.4.5 Default)
1. **Current State:** **V0.4.5** is implemented, verified, and committed on `feature/jump-rope-optimization` (`324 passed, 2 skipped, 32 deselected`, 134-round `tools/replay_ab.py` `early_floor=0, early_arc=0, dt<350=0, wipes: 101->33 (-67.3%), floor_tp: 3867->63 (-98.4%), min_match=87.6%`, `diag_35..36 match=99.6%–100.0%`, `--check-jump-model-only --backend gpu` `passed: true, tensorrt-fp16, torch_imported: false`). Builds on V0.4.4's Phase C.5 breakthrough (**First dual `999`-cap hits on Kanade [mean `852.17`, med `900.0`], Roboco PB `934` / Mean PB `713.00`, `h100/h115 = 135/135 (100%)`**) while resolving `12/27 (44.4%)` of remaining V0.4.4 failures (`partial_visible_bounds`/`kt<=405` whip rescue, slow `HALF_A` Kalman acceleration rescue, and surgical `3a/3b/3c` braking `100.0 ms` hold).
2. **Run Phase C.6 Live Test (Kanade 6 rounds `diag_37_kanade_V0.45_six round` + Roboco 4 rounds `diag_38_roboko_V0.45_four round`, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Since no ONNX/TRT model files changed in V0.4.5, TensorRT loads the cached V0.4 FP16 engine immediately without rebuilding.)*
3. **V0.4.5 Acceptance & Remaining Cluster 5 Target:**
   - Target `>= 90%` `999`-cap consistency across Kanade & Roboco (`>= 750–999`).
   - If any residual failures persist after V0.4.5, inspect Cluster 5 (`floor` HMM post-passage `ph=0.77–0.85` / `0.30–0.48` stall trap under heavy bowls + `red_fire`).
4. **V1.0 Finalization & UI Redesign:**
   - Once `>= 90%` 999-cap hit rate is verified across 20 live rounds, execute the UI redesign & launcher polish per user request.
