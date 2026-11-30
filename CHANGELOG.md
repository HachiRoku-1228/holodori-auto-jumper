# CHANGELOG.md

## [Unreleased - feature/jump-rope-optimization]

### V0.2 (Experimental — Offline Tested)
- Added `components/jump_rope/controller/kalman_phase.py` (`AlphaBetaPhaseTracker`, `compute_hold_ms`, `V02KalmanPolicy`), selectable via `JUMPROPE_POLICY=v02`.
- Extended `BoxDecision` (`controller/decision.py`) and `Pulse.press()` (`input_pulse.py`) with bounded variable `hold_ms` (`8.0–45.0 ms`, default `25.0 ms`), wired through `JumpRopeBot.tap_jump` & `_native` (`jump_rope_bot.py`).
- Added unit tests in `components/jump_rope/tests/test_v02_kalman_pulse.py`.

### V0.1 (Default Policy — Offline Verified)
- Added `components/jump_rope/controller/fsm_policy.py` (`DropoutTolerantPlayer`, `OptimizedJumpPolicy`) enforcing explicit FSM states, `self.armed` + live-contradiction guard on `floor_reservation_due`/`arc_reservation_due`, `<=80 ms` marker dropout carry, `<=180 ms` rope occlusion carry, and bounded late-window rescue.
- Added `components/jump_rope/ring_diagnostics.py` (`RingBufferRecorder`) and opt-in `ring_buffer=False` in `diagnostics.py` for zero-I/O normal gameplay telemetry.
- Added offline analysis & A/B replay tools: `tools/analyze_diagnostics.py`, `tools/analyze_videos.py`, `tools/replay_ab.py`.
- Added unit tests in `components/jump_rope/tests/test_ring_diagnostics.py` and `components/jump_rope/tests/test_v01_policy.py`.

### V0.0 (`c5ee743`)
- Fixed `DXGI_ERROR_UNSUPPORTED (-2005270524)` in `components/jump_rope/vision.py` via multi-adapter `(device_idx, output_idx)` probing in `DxgiCapture` and seamless `MssCapture` fallback in `GameCapture`.
- Updated `BotConfig.validate()` (`window_control.py`) and `capture_initialization_ready` telemetry (`jump_rope_bot.py`).
- Added unit tests in `components/jump_rope/tests/test_capture.py`.
