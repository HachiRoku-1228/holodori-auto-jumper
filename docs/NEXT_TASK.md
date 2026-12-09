# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase C.7: Live Benchmark & GPU Load Audit on V0.5 Default)
1. **Current State:** **V0.5** is implemented, verified, and committed on `feature/jump-rope-optimization`:
   - **Unit Tests & Backend Smoke Checks:** `pytest -q -m "not gui"` (**`326 passed, 2 skipped, 32 deselected in 14.37s`**), `--check-jump-model-only --backend directml` (`passed: true, onnx-directml, torch_imported: false`), and `--check-jump-model-only --backend gpu` (`passed: true, tensorrt-fp16, torch_imported: false`).
   - **144-Round Offline A/B (`tools/replay_ab.py` across `diag_04..diag_38`):** `v02` (`early_floor=0, early_arc=0, dt<350=0, wipes: 108->40 (-63.0%), floor_tp: 4397->69 (-98.4%), min_match=87.6%, diag_37..38 match=99.46%–100.0%`).
   - **Lossless Rectangular `384×640` Perception (`CandB_384_rect`, `-39.6%` FLOPs `5.3->3.2G`):** `HARD_17` `16/17->17/17` (`IoU 0.6595->0.7725`), `990` JPGs `956->976` (`DML P50 12.07->7.52 ms [-37.7%]`), `CLEAN_260 100%/100%`, TRT FP16 total `P50 4.694->4.000 ms [-14.8%]`, `diag_26` misses `6->1 (-83.3%)`.
   - **Controller (`v05_arc_bw_brake_hold` + `25 ms` floor):** Targets `8/29` Phase C.6 (`diag_37` Kanade `713.83` [`2x 999`], `diag_38` Roboco `659.75` [`1st 999`]) `arc blue_wind`-ending brake failures (`8/8` rescued in 12s-warmed replay, `0` late jumps across 248 OK jumps).
2. **Run Phase C.7 Live Test (Kanade 6 rounds `diag_39_kanade_V0.5_six round` + Roboco 4 rounds `diag_40_roboko_V0.5_four round`, 1-round exports, `tensorrt-fp16`, timing `0`, Developer Mode ON):**
   ```powershell
   D:\Holodori_JumpingRope\hoppin-rope-opt\.venv\Scripts\python.exe D:\Holodori_JumpingRope\hoppin-rope-opt\components\jump_rope\main_ui.py
   ```
   - *(Note: Because the model input dimension changed from `640×640` to `384×640`, the very first live launch on host will compile and cache the new TensorRT engine in `LocalAppData` once (~4–5 minutes); subsequent launches start instantaneously.)*
3. **Verify Phase C.7 Targets:**
   - Record combined RTX 4050 Laptop GPU utilization (targeting drop from ~90% toward ~60%), host capture FPS / reduction of `>50 ms` frame stalls (`5/29` in Phase C.6), elimination of `arc blue_wind`-ending brake losses (`8/29`), and `999`-cap consistency across Kanade & Roboco.
4. **Post-V0.5 Roadmap (User-Prioritized):**
   1. **UI Polish & Program Interface Optimization:** Execute the launcher/UI redesign once single-player V0.5 live stability is confirmed.
   2. **Optional Multiplayer Mode Adaptation:** Evaluate single-heart death + respawn-wait behavior (separate branch/build for testing if needed before public release).
   3. **Open-Source GitHub Release Prep:** Clean repository documentation, AGPL-3.0 + upstream `Holodori-Auto` / `HoppinRope` attribution (`LICENSES.md`, `components/jump_rope/NOTICE.md`, `SOURCE-ORIGINS.json`), and cross-GPU (GTX 16xx / RTX 20–40 TensorRT & DirectML) guidance.
