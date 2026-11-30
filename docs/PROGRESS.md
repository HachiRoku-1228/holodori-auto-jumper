# PROGRESS.md

- **2026-11-30 (Session 1 — Phase A):**
  - Bootstrapped isolated portable toolchain (`D:\Holodori_JumpingRope\.tools\`) & repo `hoppin-rope-opt/` on branch `feature/jump-rope-optimization` (`05554cb` baseline).
  - Verified Python 3.13.7 `.venv` with `onnxruntime-directml==1.24.4` and `accelerators/tensorrt` (`--check-only` passed for both `tensorrt-fp16` and `onnx-directml`).
  - Completed forensic analysis of 3 `diagnostics.json` (`tools/analyze_diagnostics.py`) and 6 `.mp4` videos (`tools/analyze_videos.py`, including user-added `06_auto_pekora139_two round.mp4`).
  - Implemented & committed **V0.0** (`c5ee743`): DXGI multi-adapter probe + `MssCapture` fallback (`vision.py`, `window_control.py`, `jump_rope_bot.py`, `tests/test_capture.py`).
  - Built `ring_diagnostics.py` (with `ring_buffer` opt-in in `diagnostics.py`) & `tools/replay_ab.py` A/B replay harness.
  - Implemented & offline-validated **V0.1** (`aa7b685`, default in `jump_rope_bot.py`) and **V0.2** experimental (`03412e1`, `controller/kalman_phase.py`, `hold_ms`).
- **2026-11-30 (Session 2 — Phase B Forensics & V0.1.1):**
  - Analyzed 14 Phase B V0.1 live rounds across 6 new `diagnostics.json` (`diag_07..10`): Kanade reached **409 / Best 428** (n=6: mean `260.2`, median `238.5`, >=300 `33.3%`), Roboco reached **~356 / taps=362** (n=4: mean `~224.3`, >=300 `25.0%`), `e2e=12.3/18.1/21.1ms`, `31/34` OK floor `v01_late_rescue` rescues.
  - Identified 4 root causes explaining `145–409` variance (`RC-1` `HALF_B` floor asymmetry `14/14` vs `0/270` `HALF_A`, `RC-2` stale reservation leak, `RC-3` 1-frame marker outlier wipe, `RC-4` high-speed arc cycle).
  - Implemented & verified **V0.1.1** surgical fixes in `controller/fsm_policy.py` + 4 new unit tests (`292 passed, 2 skipped`) + upgraded `tools/replay_ab.py` to 13-round parallel A/B replay (`early_floor: 71 -> 0`, `early_arc: 3 -> 0`, `ground_wipes: 12 -> 4`, `min_match=96.3%`).
  - Next: Pause for Phase B.2 live testing (V0.1.1 default `v01`, then optional `v02` test).
