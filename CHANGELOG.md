# CHANGELOG.md

## [Unreleased - feature/jump-rope-optimization]

### V0.2.1 (New Default Policy — Offline 21-Round Verified)
- Promoted `V02KalmanPolicy` (`v02`) to default policy in `components/jump_rope/jump_rope_bot.py` (`JUMPROPE_POLICY` defaults to `'v02'`; `'v01'` and `'baseline'` remain selectable).
- Added causal `floor` anti-teleport gate (`floor_phase_gate_cycles=0.12`) in `components/jump_rope/controller/phase.py` and enabled in `OptimizedJumpPolicy` (`fsm_policy.py`), cutting `floor` half-cycle teleports by `-97.9%` (`283 -> 6` across 21 rounds).
- Added `v02_kalman_window_rescue` in `components/jump_rope/controller/kalman_phase.py` to rescue partial-occlusion `arc` `awm`-collapse passages using smooth Kalman `ktte`.
- Added unit tests (`test_floor_phase_gate_prevents_half_cycle_teleport`, `test_v02_kalman_window_rescue_triggers_on_partial_occlusion_awm_collapse`) and `floor_phase_teleports` tracking in `tools/replay_ab.py` (`294 passed, 2 skipped`).

### V0.1.1 (Superseded by V0.2.1)
- Updated `components/jump_rope/controller/fsm_policy.py`:
  - `DropoutTolerantPlayer`: rejects 1–3 frame marker teleports (`(ground - y) > 0.16`, X jump `> marker_x_jump`, or outside `main_x_range`) via `<=80ms` carry instead of wiping `self.ground` (`RC-3`).
  - `OptimizedJumpPolicy`: adds `_half_b_floor_boost_ms` (`0–42ms` boost for slow `HALF_B` `phase in [0.45, 0.78)`, `v01_floor_half_b_lead`) and raises floor `v01_late_rescue` minimum to `floor_late_rescue_min_ms=110.0` (`arc` remains `35.0ms`, `RC-1`).
  - `OptimizedJumpPolicy`: proactively clears `floor_pending`/`arc_pending` whenever live `event_center_ms` diverges by `>65ms/60ms` and enforces contradiction guard regardless of `used_current_observation` (`RC-2`).
- Added 4 unit tests in `components/jump_rope/tests/test_v01_policy.py` (`292 passed, 2 skipped`).
- Upgraded `tools/replay_ab.py` to multi-round recursive replay (`rglob("diagnostics.json")`, `--workers`) covering 13 valid rounds across Baseline and Phase B V0.1.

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
