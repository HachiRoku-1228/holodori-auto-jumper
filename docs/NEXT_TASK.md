# NEXT_TASK.md — Cross-Session Handoff

## Immediate Next Step (Phase B: Live Validation of V0.0 + V0.1)
1. User runs **5–10 live rounds** in *hololive Dreams* with **Otonose Kanade** (primary) and **3–5 rounds** with **Roboco-san** (control), using `tensorrt-fp16` backend (`main_ui.py`) and **Developer Mode ON**.
2. Collect newly generated `%LOCALAPPDATA%\HololiveJumpRopeAuto\sessions\<timestamp>\` folders into `D:\Holodori_JumpingRope\Holodori-videos\`.
3. Once user returns live diagnostic folders:
   - Run `tools/analyze_diagnostics.py` on the new folders to compute V0.1 live score stats (`min/max/mean/median/std`, 300/500/750/900/999 hit rates, failure reasons, `P50/P95/P99` latency, and `extra_inputs`).
   - Update `docs/BENCHMARK.md` and `docs/EXPERIMENTS.md`.
   - If V0.1 clears `avg >= 300` and eliminates anomalous extra inputs, activate/test **V0.2** (`$env:JUMPROPE_POLICY = 'v02'`) for Kalman phase prediction + dynamic `hold_ms` (`14–25 ms`).
   - If GOD-tier (`150+`) rope dropouts exceed `180–220 ms` (like the `344.9 ms` 18-frame streak in `diag_05_kanade_288`), plan **V0.3** phase-locked coasting + training/contrast augmentation for `rope.pt` / detector confidence.
