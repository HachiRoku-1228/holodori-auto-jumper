# PROGRESS.md

- **2026-11-30 (Session 1 — Phase A):**
  - Bootstrapped isolated portable toolchain (`D:\Holodori_JumpingRope\.tools\`) & repo `hoppin-rope-opt/` on branch `feature/jump-rope-optimization` (`05554cb` baseline).
  - Verified Python 3.13.7 `.venv` with `onnxruntime-directml==1.24.4` and `accelerators/tensorrt` (`--check-only` passed for both `tensorrt-fp16` and `onnx-directml`).
  - Completed forensic analysis of 3 `diagnostics.json` (`tools/analyze_diagnostics.py`) and 6 `.mp4` videos (`tools/analyze_videos.py`, including user-added `06_auto_pekora139_two round.mp4`).
  - Implemented & committed **V0.0** (`c5ee743`): DXGI multi-adapter probe + `MssCapture` fallback (`vision.py`, `window_control.py`, `jump_rope_bot.py`, `tests/test_capture.py`).
  - Built `ring_diagnostics.py` (with `ring_buffer` opt-in in `diagnostics.py`) & `tools/replay_ab.py` A/B replay harness.
  - Implemented & offline-validated **V0.1** (`controller/fsm_policy.py`, default in `jump_rope_bot.py`) and **V0.2** experimental (`controller/kalman_phase.py`, `hold_ms` in `controller/decision.py` & `input_pulse.py`).
  - Next: Pause for Phase B live testing (Kanade primary + Roboco control).
